"""Command-line interface: report / discover / check."""
from __future__ import annotations

import calendar
from datetime import date, datetime
from pathlib import Path

import click

from consumption_agent import REPORTING_EPOCH, __version__
from consumption_agent.config import load_config, load_subscriptions, mask, env
from consumption_agent.delivery import deliver
from consumption_agent.discovery import discover as discover_tools
from consumption_agent.providers import ALL_PROVIDERS, build_enabled
from consumption_agent.report import build_html, build_markdown

_EPOCH = datetime.strptime(REPORTING_EPOCH, "%Y-%m-%d").date()
_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


def _parse(d: str | None, fallback: date) -> date:
    return datetime.strptime(d, "%Y-%m-%d").date() if d else fallback


def _clamp_epoch(d: date) -> date:
    return max(d, _EPOCH)


@click.group()
@click.version_option(__version__)
def cli():
    """Track AI tool token consumption and cost."""


@cli.command()
@click.option("--start", default=None, help="YYYY-MM-DD (defaults to month start).")
@click.option("--end", default=None, help="YYYY-MM-DD (defaults to month end).")
@click.option("--no-send", is_flag=True, help="Generate but do not deliver.")
def report(start, end, no_send):
    """Generate (and deliver) a consumption report for a period."""
    today = date.today()
    month_start = today.replace(day=1)
    month_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])

    start_d = _clamp_epoch(_parse(start, month_start))
    end_d = _parse(end, month_end)
    click.echo(f"Reporting window: {start_d} → {end_d}")

    config = load_config()
    providers = build_enabled(config)
    if not providers:
        click.echo("No providers configured. Set provider API keys in .env.")

    results = []
    for p in providers:
        click.echo(f"  fetching {p.name}…")
        res = p.fetch(start_d, end_d)
        if not res.ok:
            click.echo(f"    ⚠️ connectivity alert: {res.error}")
        results.append(res)

    configured = {p.name for p in providers}
    discovered = discover_tools(configured)
    subscriptions = load_subscriptions(config)

    md = build_markdown(start_d, end_d, results, discovered, subscriptions)
    html = build_html(start_d, end_d, results, discovered, subscriptions)

    _REPORTS_DIR.mkdir(exist_ok=True)
    stamp = f"{start_d}_{end_d}"
    (_REPORTS_DIR / f"report_{stamp}.md").write_text(md)
    (_REPORTS_DIR / f"report_{stamp}.html").write_text(html)
    click.echo(f"Saved reports/report_{stamp}.md")

    if no_send:
        return
    subject = f"AI Consumption Report {start_d} → {end_d}"
    for line in deliver(subject, md, html):
        click.echo(f"  {line}")


@cli.command()
@click.option("--host", default="127.0.0.1", help="Bind host.")
@click.option("--port", default=8000, type=int, help="Bind port.")
@click.option("--reload", is_flag=True, help="Auto-reload on code changes (dev).")
def serve(host, port, reload):
    """Run the web dashboard (FastAPI + React) on http://host:port."""
    try:
        import uvicorn
    except ImportError:
        raise SystemExit("uvicorn not installed. Run: pip install 'fastapi' 'uvicorn[standard]'")
    click.echo(f"Serving dashboard on http://{host}:{port}")
    uvicorn.run("consumption_agent.api:app", host=host, port=port, reload=reload)


@cli.command()
def discover():
    """Scan locally for AI tools you may not be tracking yet."""
    config = load_config()
    configured = {p.name for p in build_enabled(config)}
    tools = discover_tools(configured)
    if not tools:
        click.echo("No AI tools detected in this environment.")
        return
    for t in tools:
        mark = "tracked" if t.configured else "NOT tracked"
        click.echo(f"  [{mark}] {t.name}  ({t.evidence})")


@cli.command()
def check():
    """Verify connectivity + credentials for every provider."""
    config = load_config()
    any_issue = False
    for name, cls in ALL_PROVIDERS.items():
        p = cls(config)
        if not p.is_configured():
            click.echo(f"  {name}: ⚠️ no credentials (skipped)")
            any_issue = True
            continue
        res = p.fetch(_EPOCH, _EPOCH)
        if res.ok:
            click.echo(f"  {name}: ✅ connected")
        else:
            click.echo(f"  {name}: ❌ {res.error}")
            any_issue = True

    # Surface delivery readiness too.
    click.echo("Delivery:")
    click.echo(f"  email -> {env('REPORT_EMAIL_TO') or '<not set>'}")
    click.echo(f"  twilio sid -> {mask(env('TWILIO_ACCOUNT_SID'))}")

    raise SystemExit(1 if any_issue else 0)
