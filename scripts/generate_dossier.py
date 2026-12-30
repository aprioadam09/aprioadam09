"""Generate custom TVA CRT Dossier hero SVGs (dark & light) for GitHub profile README."""

from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageOps

USERNAME = os.environ.get("GITHUB_USERNAME", "aprioadam09")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
PORTRAIT_PATH = ROOT / "assets" / "portrait.jpg"
OUT_DARK = ROOT / "assets" / "dossier-dark.svg"
OUT_LIGHT = ROOT / "assets" / "dossier-light.svg"


def _http_json(url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {
        "User-Agent": "aprioadam09-profile-generator",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_stats() -> dict[str, Any]:
    """Fetch live GitHub metrics via GraphQL (with token) or public REST API fallback."""
    stats = {
        "repos": 24,
        "commits": 520,
        "stars": 12,
        "followers": 10,
        "created_at": "2022-09-01T00:00:00Z",
        "top_langs": "Python · TypeScript · Next.js",
    }

    if TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            createdAt
            followers { totalCount }
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
              totalCount
              nodes {
                stargazerCount
                primaryLanguage { name }
              }
            }
            contributionsCollection {
              totalCommitContributions
              restrictedContributionsCount
            }
          }
        }
        """
        try:
            res = _http_json(
                "https://api.github.com/graphql",
                {"query": query, "variables": {"login": USERNAME}},
            )
            user = res["data"]["user"]
            repo_nodes = user["repositories"]["nodes"]
            lang_counts: dict[str, int] = {}
            total_stars = 0
            for node in repo_nodes:
                total_stars += node.get("stargazerCount", 0)
                lang = (node.get("primaryLanguage") or {}).get("name")
                if lang:
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
            top_langs = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])[:3]]
            cc = user["contributionsCollection"]
            stats["repos"] = user["repositories"]["totalCount"]
            stats["stars"] = total_stars
            stats["followers"] = user["followers"]["totalCount"]
            stats["commits"] = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
            stats["created_at"] = user["createdAt"]
            if top_langs:
                stats["top_langs"] = " · ".join(top_langs)
            return stats
        except Exception as exc:
            print(f"[dossier] GraphQL fetch failed, falling back to REST: {exc}")

    # Public REST fallback (no token needed)
    try:
        user = _http_json(f"https://api.github.com/users/{USERNAME}")
        repos = _http_json(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner")
        stats["repos"] = user.get("public_repos", stats["repos"])
        stats["followers"] = user.get("followers", stats["followers"])
        stats["created_at"] = user.get("created_at", stats["created_at"])
        if isinstance(repos, list):
            stats["stars"] = sum(r.get("stargazers_count", 0) for r in repos)
            lang_counts: dict[str, int] = {}
            for r in repos:
                if not r.get("fork") and r.get("language"):
                    lang = r["language"]
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
            top_langs = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])[:3]]
            if top_langs:
                stats["top_langs"] = " · ".join(top_langs)
    except Exception as exc:
        print(f"[dossier] REST fetch failed, using defaults: {exc}")

    return stats


def format_uptime(created_at_iso: str) -> str:
    try:
        created = dt.datetime.fromisoformat(created_at_iso.replace("Z", "+00:00"))
    except ValueError:
        return "4 yrs, 3 mos"
    now = dt.datetime.now(dt.timezone.utc)
    months = (now.year - created.year) * 12 + (now.month - created.month)
    if now.day < created.day:
        months -= 1
    months = max(1, months)
    years, rem_months = divmod(months, 12)
    if years == 0:
        return f"{rem_months} mos"
    return f"{years} yrs, {rem_months} mos"


def build_portrait_data_uri(mode: str) -> str:
    """Resize and grade portrait.jpg into a compact base64 JPEG tailored to dark/light theme."""
    if not PORTRAIT_PATH.exists():
        return ""
    img = Image.open(PORTRAIT_PATH).convert("RGB")
    img = ImageOps.fit(img, (216, 224), method=Image.Resampling.LANCZOS, centering=(0.5, 0.22))

    if mode == "dark":
        # Subtle warm CRT tone so the photo harmonizes with #14100C & #EE7D26
        img = ImageEnhance.Contrast(img).enhance(1.06)
        img = ImageEnhance.Color(img).enhance(0.82)
        warm = Image.new("RGB", img.size, (34, 22, 12))
        img = Image.blend(img, warm, 0.12)
    else:
        # Clean editorial warm-paper tone for Manila Paper light mode
        img = ImageEnhance.Contrast(img).enhance(1.04)
        img = ImageEnhance.Color(img).enhance(0.88)
        paper = Image.new("RGB", img.size, (246, 239, 226))
        img = Image.blend(img, paper, 0.06)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_dossier_svg(stats: dict[str, Any], mode: str) -> str:
    is_dark = mode == "dark"
    palette = (
        {
            "bg": "#14100C",
            "surface": "#1C1611",
            "card": "#221B15",
            "topbar": "#1A140F",
            "border": "#3A2D22",
            "border_soft": "#2D231A",
            "accent": "#EE7D26",
            "accent_soft": "#F3A01E",
            "green": "#34D399",
            "text": "#F3EAD9",
            "muted": "#B3A38E",
            "dim": "#85735F",
            "vig": "#14100C",
            "scan_op": "0.055",
            "badge_bg": "#241B13",
            "pill_bg": "#152821",
            "pill_border": "#235342",
        }
        if is_dark
        else {
            "bg": "#F6EFE2",
            "surface": "#EFE6D5",
            "card": "#FAF5EB",
            "topbar": "#E9DEC9",
            "border": "#CBB99F",
            "border_soft": "#DACBB4",
            "accent": "#C85A17",
            "accent_soft": "#A95B12",
            "green": "#15803D",
            "text": "#1C1611",
            "muted": "#5C4D3E",
            "dim": "#7D6A56",
            "vig": "#EFE6D5",
            "scan_op": "0.025",
            "badge_bg": "#E7DAC4",
            "pill_bg": "#E0F2E9",
            "pill_border": "#9AD1B5",
        }
    )

    uptime = format_uptime(stats["created_at"])
    portrait_uri = build_portrait_data_uri(mode)
    top_langs = _esc(stats["top_langs"])

    metrics = [
        ("01", "REPOS", str(stats["repos"])),
        ("02", "COMMITS", f"{stats['commits']:,}"),
        ("03", "STARS", str(stats["stars"])),
        ("04", "FOLLOWERS", str(stats["followers"])),
    ]

    metric_cards = []
    for idx, (num, label, val) in enumerate(metrics):
        x = 28 + idx * 146
        metric_cards.append(
            f"""
    <g transform="translate({x}, 256)">
      <rect width="136" height="72" rx="4" fill="{palette['card']}" stroke="{palette['border']}" stroke-width="1"/>
      <rect x="0" y="0" width="3" height="72" rx="1.5" fill="{palette['accent']}"/>
      <text x="14" y="21" class="mono-xs" fill="{palette['dim']}">{num} // {label}</text>
      <text x="14" y="54" class="metric-val" fill="{palette['text']}">{val}</text>
    </g>"""
        )

    photo_block = (
        f'<image href="{portrait_uri}" x="646" y="72" width="216" height="224" preserveAspectRatio="xMidYMid slice" clip-path="url(#portrait-clip)"/>'
        if portrait_uri
        else f'<rect x="646" y="72" width="216" height="224" fill="{palette["card"]}"/>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="356" viewBox="0 0 900 356" role="img" aria-label="Aprio Adam Triansyah TVA Variant Dossier">
  <defs>
    <style>
      .title {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif; font-size: 27px; font-weight: 800; letter-spacing: 1.4px; }}
      .role {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 12.5px; font-weight: 600; letter-spacing: 0.9px; }}
      .topbar-txt {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 11px; font-weight: 700; letter-spacing: 1.2px; }}
      .mono-xs {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 10px; font-weight: 700; letter-spacing: 0.9px; }}
      .field-label {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 10px; font-weight: 700; letter-spacing: 1px; }}
      .field-val {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif; font-size: 13.5px; font-weight: 600; }}
      .metric-val {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 22px; font-weight: 700; }}
      @keyframes pulseDot {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.35; }}
      }}
      .live-dot {{ animation: pulseDot 2.4s ease-in-out infinite; }}
    </style>
    <pattern id="crt-scan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="{palette['text']}" fill-opacity="{palette['scan_op']}"/>
    </pattern>
    <clipPath id="portrait-clip">
      <rect x="646" y="72" width="216" height="224" rx="4"/>
    </clipPath>
    <radialGradient id="photo-vig" cx="50%" cy="42%" r="68%">
      <stop offset="58%" stop-color="{palette['vig']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{palette['vig']}" stop-opacity="0.52"/>
    </radialGradient>
  </defs>

  <!-- Outer Chassis -->
  <rect x="1" y="1" width="898" height="354" rx="10" fill="{palette['bg']}" stroke="{palette['border']}" stroke-width="1.5"/>
  <rect x="1" y="1" width="898" height="354" rx="10" fill="url(#crt-scan)"/>

  <!-- Top Terminal Bar -->
  <path d="M 11 1 H 889 A 10 10 0 0 1 899 11 V 42 H 1 V 11 A 10 10 0 0 1 11 1 Z" fill="{palette['topbar']}"/>
  <line x1="1" y1="42" x2="899" y2="42" stroke="{palette['border']}" stroke-width="1"/>
  <rect x="18" y="14" width="14" height="14" rx="2" fill="{palette['accent']}"/>
  <text x="25" y="24.5" text-anchor="middle" font-family="Consolas, monospace" font-size="9" font-weight="800" fill="{palette['bg']}">A</text>
  <text x="42" y="25.5" class="topbar-txt" fill="{palette['text']}">AAT CHRONICLE // VARIANT DOSSIER</text>

  <text x="742" y="25.5" text-anchor="end" class="mono-xs" fill="{palette['dim']}">SERIAL 616-004116-015236</text>
  <rect x="754" y="11" width="128" height="20" rx="10" fill="{palette['pill_bg']}" stroke="{palette['pill_border']}" stroke-width="1"/>
  <circle cx="768" cy="21" r="3.5" fill="{palette['green']}" class="live-dot"/>
  <text x="778" y="24.5" class="mono-xs" fill="{palette['green']}">ONLINE · GMT+7</text>

  <!-- Left Identity Header -->
  <text x="28" y="92" class="title" fill="{palette['text']}">APRIO ADAM TRIANSYAH</text>
  <rect x="28" y="104" width="234" height="22" rx="3" fill="{palette['badge_bg']}" stroke="{palette['border']}" stroke-width="1"/>
  <rect x="28" y="104" width="4" height="22" rx="1" fill="{palette['accent']}"/>
  <text x="40" y="119" class="role" fill="{palette['accent']}">AI &amp; AUTOMATION ENGINEER</text>
  <text x="274" y="119" class="mono-xs" fill="{palette['muted']}">@{USERNAME}</text>

  <!-- Divider -->
  <line x1="28" y1="142" x2="602" y2="142" stroke="{palette['border_soft']}" stroke-width="1"/>
  <line x1="28" y1="142" x2="112" y2="142" stroke="{palette['accent']}" stroke-width="2"/>

  <!-- Telemetry 2x2 Grid -->
  <g transform="translate(28, 160)">
    <text x="0" y="10" class="field-label" fill="{palette['accent_soft']}">LOCATION</text>
    <text x="0" y="29" class="field-val" fill="{palette['text']}">Tangerang / Jakarta, Indonesia</text>

    <text x="304" y="10" class="field-label" fill="{palette['accent_soft']}">GITHUB UPTIME</text>
    <text x="304" y="29" class="field-val" fill="{palette['text']}">{uptime}</text>

    <text x="0" y="57" class="field-label" fill="{palette['accent_soft']}">CORE FOCUS</text>
    <text x="0" y="76" class="field-val" fill="{palette['text']}">Edge CV · Local LLM &amp; RAG · RPA</text>

    <text x="304" y="57" class="field-label" fill="{palette['accent_soft']}">TOP LANGUAGES</text>
    <text x="304" y="76" class="field-val" fill="{palette['text']}">{top_langs}</text>
  </g>

  <!-- 4-Card Phosphor Metric Strip -->
  {''.join(metric_cards)}

  <!-- Right Panel: TVA ID Photo Scanner Frame -->
  <rect x="634" y="60" width="240" height="268" rx="6" fill="{palette['surface']}" stroke="{palette['border']}" stroke-width="1.2"/>
  {photo_block}
  <rect x="646" y="72" width="216" height="224" rx="4" fill="url(#photo-vig)"/>
  <rect x="646" y="72" width="216" height="224" rx="4" fill="url(#crt-scan)"/>

  <!-- Corner Reticle Ticks -->
  <path d="M 652 86 V 78 H 660 M 848 78 H 856 V 86 M 652 282 V 290 H 660 M 848 290 H 856 V 282"
        fill="none" stroke="{palette['accent']}" stroke-width="2" stroke-linecap="square"/>

  <!-- Scanner Footer -->
  <text x="646" y="315" class="mono-xs" fill="{palette['muted']}">ID // AAT-09</text>
  <text x="862" y="315" text-anchor="end" class="mono-xs" fill="{palette['accent']}">VERIFIED</text>
</svg>
"""


def main() -> None:
    stats = fetch_github_stats()
    OUT_DARK.parent.mkdir(parents=True, exist_ok=True)
    OUT_DARK.write_text(render_dossier_svg(stats, "dark"), encoding="utf-8")
    OUT_LIGHT.write_text(render_dossier_svg(stats, "light"), encoding="utf-8")
    print(f"[dossier] Generated {OUT_DARK.name} ({OUT_DARK.stat().st_size} bytes)")
    print(f"[dossier] Generated {OUT_LIGHT.name} ({OUT_LIGHT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
