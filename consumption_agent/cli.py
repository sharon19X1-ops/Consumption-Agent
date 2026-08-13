"""Command-line interface: report / discover / check."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import click

from consumption_agent import REPORTING_EPOCH, __version__, service
from consumption_agent.config import load_config, load_subscriptions, mask, env
from consumption_agent.delivery import deliver
from consumption_agent.discovery import discover as discover_tools
from consumption_agent.providers import ALL_PROVIDERS, build_enabled
from consumption_agent.report import build_csv, build_data, build_html, build_markdown

_EPOCH = datetime.strptime(REPORTING_EPOCH, "%Y-%m-%d").date()
_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


def _parse(d: str | None, fallback: date) -> date:
    if not d:
        return fallback
    try:
        return datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        raise click.BadParameter(f"{d!r} is not a valid date (use YYYY-MM-DD)")


def _clamp_epoch(d: date) -> date:
    return max(d, _EPOCH)


@click.group()
@click.version_option(__version__)
def cli():
    """Track AI tool token consumption and cost."""


@cli.command()
@click.option("--start", default=None, help="YYYY-MM-DD (defaults to month start).")
@click.option("--end", default=None, help="YYYY-MM-DD (defaults to month end).")
@click.option("--last-month", is_flag=True,
              help="Report the previous calendar month (for scheduled runs).")
@click.option("--no-send", is_flag=True, help="Generate but do not deliver.")
def report(start, end, last_month, no_send):
    """Generate (and deliver) a consumption report for a period."""
    if last_month:
        default_start, default_end = service.previous_month_window()
    else:
        default_start, default_end = service.default_window()

    start_d = _clamp_epoch(_parse(start, default_start))
    end_d = _parse(end, default_end)
    if end_d < start_d:
        raise click.BadParameter("end must be on or after start")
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

    data = build_data(start_d, end_d, results, discovered, subscriptions)
    md = build_markdown(start_d, end_d, results, discovered, subscriptions)
    html = build_html(start_d, end_d, results, discovered, subscriptions)
    csv_text = build_csv(data)

    _REPORTS_DIR.mkdir(exist_ok=True)
    stamp = f"{start_d}_{end_d}"
    (_REPORTS_DIR / f"report_{stamp}.md").write_text(md)
    (_REPORTS_DIR / f"report_{stamp}.html").write_text(html)
    (_REPORTS_DIR / f"report_{stamp}.csv").write_text(csv_text)
    click.echo(f"Saved reports/report_{stamp}.md, .html, .csv")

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
