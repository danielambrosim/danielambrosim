#!/usr/bin/env python3
"""Gera assets/github-stats.pt.svg e .en.svg com a atividade dos últimos 12 meses.

Usa só a biblioteca padrão. Lê o token em GITHUB_TOKEN (ou GH_TOKEN) e o
usuário em GITHUB_USER (padrão: danielambrosim). Se a API falhar, sai com
erro e NÃO sobrescreve o SVG existente, para o README nunca quebrar.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("GITHUB_USER", "danielambrosim")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
ASSETS = Path(__file__).resolve().parent.parent / "assets"

TEXT = {
    "pt": {
        "title": "Atividade no GitHub",
        "sub": "Últimos 12 meses · {n} contribuições",
        "labels": ["COMMITS", "PULL REQUESTS", "REPOSITÓRIOS PÚBLICOS", "DIAS ATIVOS", "MAIOR SEQUÊNCIA"],
        "unit": "d",
        "week": "{v} contribuições na semana",
        "foot": "Contribuições por semana · atualizado em {d} por GitHub Actions",
        "date": "%d/%m/%Y",
        "desc": "{n} contribuições nos últimos 12 meses.",
        "alt": "Atividade de {u} no GitHub",
    },
    "en": {
        "title": "GitHub activity",
        "sub": "Last 12 months · {n} contributions",
        "labels": ["COMMITS", "PULL REQUESTS", "PUBLIC REPOSITORIES", "ACTIVE DAYS", "LONGEST STREAK"],
        "unit": "d",
        "week": "{v} contributions this week",
        "foot": "Contributions per week · updated {d} by GitHub Actions",
        "date": "%Y-%m-%d",
        "desc": "{n} contributions in the last 12 months.",
        "alt": "{u} GitHub activity",
    },
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch():
    if not TOKEN:
        sys.exit("Defina GITHUB_TOKEN ou GH_TOKEN.")
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data or not data.get("data", {}).get("user"):
        sys.exit(f"Erro na API: {data.get('errors')}")
    return data["data"]["user"]


def longest_streak(days):
    longest = run = 0
    for d in days:
        run = run + 1 if d > 0 else 0
        longest = max(longest, run)
    return longest


def build_svg(user, lang):
    t = TEXT[lang]
    cc = user["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]
    days = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks][-52:]
    active_days = sum(1 for d in days if d > 0)
    longest = longest_streak(days)

    values = [
        cc["totalCommitContributions"],
        cc["totalPullRequestContributions"],
        user["repositories"]["totalCount"],
        active_days,
        f"{longest} {t['unit']}",
    ]
    tiles = list(zip(t["labels"], values))
    total = cc["contributionCalendar"]["totalContributions"]

    w, h = 840, 300
    pad = 28
    tile_w = (w - 2 * pad - 4 * 12) / 5
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">',
        f'<title id="t">{escape(t["alt"].format(u=USER))}</title>',
        f'<desc id="d">{t["desc"].format(n=total)}</desc>',
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1220"/><stop offset="1" stop-color="#111c33"/></linearGradient>'
        '<linearGradient id="bar" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#2f81f7"/><stop offset="1" stop-color="#2dd4bf"/></linearGradient></defs>',
        f'<rect width="{w}" height="{h}" rx="12" fill="url(#bg)" stroke="#263450"/>',
        f'<rect x="0" y="0" width="6" height="{h}" rx="3" fill="#2f81f7"/>',
        f'<text x="{pad}" y="38" fill="#e6edf3" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="18" font-weight="600">{escape(t["title"])}</text>',
        f'<text x="{pad}" y="58" fill="#8b9bb4" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="12">{escape(t["sub"].format(n=total))}</text>',
    ]
    for i, (label, value) in enumerate(tiles):
        x = pad + i * (tile_w + 12)
        out += [
            f'<rect x="{x:.1f}" y="76" width="{tile_w:.1f}" height="64" rx="8" fill="#0d1526" stroke="#263450"/>',
            f'<text x="{x + 14:.1f}" y="104" fill="#e6edf3" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="24" font-weight="700">{escape(str(value))}</text>',
            f'<text x="{x + 14:.1f}" y="127" fill="#8b9bb4" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="9.5" letter-spacing="0.6">{escape(label)}</text>',
        ]
    chart_top, chart_h = 168, 92
    chart_w = w - 2 * pad
    peak = max(weekly) or 1
    slot = chart_w / len(weekly)
    out.append(f'<line x1="{pad}" y1="{chart_top + chart_h}" x2="{w - pad}" y2="{chart_top + chart_h}" stroke="#263450"/>')
    for i, v in enumerate(weekly):
        bh = max(2.0, (v / peak) * chart_h) if v else 2.0
        fill = "url(#bar)" if v else "#1c2a44"
        out.append(
            f'<rect x="{pad + i * slot + 1:.1f}" y="{chart_top + chart_h - bh:.1f}" width="{slot - 2:.1f}" height="{bh:.1f}" rx="2" fill="{fill}"><title>{t["week"].format(v=v)}</title></rect>'
        )
    today = dt.date.today().strftime(t["date"])
    out += [
        f'<text x="{pad}" y="{h - 12}" fill="#5f708c" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="10">{escape(t["foot"].format(d=today))}</text>',
        "</svg>",
    ]
    return "\n".join(out)


def main():
    user = fetch()
    ASSETS.mkdir(parents=True, exist_ok=True)
    for lang in TEXT:
        svg = build_svg(user, lang)
        path = ASSETS / f"github-stats.{lang}.svg"
        path.write_text(svg, encoding="utf-8")
        print(f"OK: {path}")


if __name__ == "__main__":
    main()
