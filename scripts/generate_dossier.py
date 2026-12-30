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


EXCLUDED_LANGUAGES = {"Jupyter Notebook", "C", "HTML", "CSS", "Shell", "Makefile"}
DEFAULT_TOP_LANGS = "Python · TypeScript · JavaScript"


def fetch_github_stats() -> dict[str, Any]:
    """Fetch live GitHub metrics via GraphQL (with token) or public REST API fallback."""
    stats = {
        "repos": 24,
        "commits": 520,
        "stars": 12,
        "followers": 10,
        "created_at": "2022-09-01T00:00:00Z",
        "top_langs": DEFAULT_TOP_LANGS,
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
                if lang and lang not in EXCLUDED_LANGUAGES:
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
            top_langs = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])[:3]]
            for fallback_lang in ("Python", "TypeScript", "JavaScript"):
                if len(top_langs) >= 3:
                    break
                if fallback_lang not in top_langs:
                    top_langs.append(fallback_lang)
            cc = user["contributionsCollection"]
            stats["repos"] = user["repositories"]["totalCount"]
            stats["stars"] = total_stars
            stats["followers"] = user["followers"]["totalCount"]
            stats["commits"] = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
            stats["created_at"] = user["createdAt"]
            stats["top_langs"] = " · ".join(top_langs[:3])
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
                lang = r.get("language")
                if not r.get("fork") and lang and lang not in EXCLUDED_LANGUAGES:
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
            top_langs = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])[:3]]
            for fallback_lang in ("Python", "TypeScript", "JavaScript"):
                if len(top_langs) >= 3:
                    break
                if fallback_lang not in top_langs:
                    top_langs.append(fallback_lang)
            stats["top_langs"] = " · ".join(top_langs[:3])
    except Exception as exc:
        print(f"[dossier] REST fetch failed, using defaults: {exc}")

    return stats


def format_uptime(created_at_iso: str) -> str:
    try:
        created = dt.datetime.fromisoformat(created_at_iso.replace("Z", "+00:00"))
    except ValueError:
        return "2 yrs, 10 mos, 15 days"
    now = dt.datetime.now(dt.timezone.utc)
    if now <= created:
        return "0 days"

    years = now.year - created.year
    months = now.month - created.month
    days = now.day - created.day

    if days < 0:
        # Borrow days from the previous month
        first_of_this_month = now.replace(day=1)
        prev_month_last_day = (first_of_this_month - dt.timedelta(days=1)).day
        days += prev_month_last_day
        months -= 1

    if months < 0:
        months += 12
        years -= 1

    parts = []
    if years > 0:
        parts.append(f"{years} {'yr' if years == 1 else 'yrs'}")
    if months > 0 or years > 0:
        parts.append(f"{months} {'mo' if months == 1 else 'mos'}")
    parts.append(f"{days} {'day' if days == 1 else 'days'}")
    return ", ".join(parts)


def build_portrait_data_uri(mode: str) -> str:
    """Resize portrait.jpg into a compact base64 JPEG matching the TVA ID card 276x360 frame."""
    if not PORTRAIT_PATH.exists():
        return ""
    img = Image.open(PORTRAIT_PATH).convert("RGB")
    img = ImageOps.fit(img, (207, 270), method=Image.Resampling.LANCZOS, centering=(0.5, 0.22))
    img = ImageEnhance.Contrast(img).enhance(1.04)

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
        x = 28 + idx * 154
        metric_cards.append(
            f"""
    <g transform="translate({x}, 258)">
      <rect width="144" height="74" rx="4" fill="{palette['card']}" stroke="{palette['border']}" stroke-width="1"/>
      <rect x="0" y="0" width="3" height="74" rx="1.5" fill="{palette['accent']}"/>
      <text x="14" y="21" class="mono-xs" fill="{palette['dim']}">{num} // {label}</text>
      <text x="14" y="55" class="metric-val" fill="{palette['text']}">{val}</text>
    </g>"""
        )

    card_photo = (
        f'<image href="{portrait_uri}" x="162" y="430" width="276" height="360" preserveAspectRatio="xMidYMid slice"/>'
        if portrait_uri
        else '<rect x="162" y="430" width="276" height="360" fill="#1C2233"/>'
    )

    tva_id_card = f"""
  <!-- Right Panel: 1:1 Authentic TVA ID Card -->
  <g clip-path="url(#idcard-clip)">
    <svg x="674" y="56" width="190" height="285" viewBox="0 0 600 900">
      <defs>
        <clipPath id="tva-photo-clip">
          <rect x="162" y="430" width="276" height="360" rx="2"/>
        </clipPath>
        <radialGradient id="tva-photo-vig" cx="50%" cy="42%" r="68%">
          <stop offset="55%" stop-color="#111520" stop-opacity="0"/>
          <stop offset="100%" stop-color="#111520" stop-opacity="0.58"/>
        </radialGradient>
      </defs>
      <rect width="600" height="900" fill="#111520"/>
      <rect x="4" y="0" width="14" height="900" fill="#EE7D26"/>
      <rect x="582" y="0" width="14" height="900" fill="#EE7D26"/>
      <path d="M 33 0 V 200 L 29 208 V 900" fill="none" stroke="#EE7D26" stroke-width="4"/>
      <path d="M 567 0 V 200 L 571 208 V 900" fill="none" stroke="#EE7D26" stroke-width="4"/>
      <path d="M 54 0 V 44 L 72 60 V 188 L 48 214" fill="none" stroke="#EE7D26" stroke-width="2.5" opacity="0.85"/>
      <path d="M 546 0 V 44 L 528 60 V 188 L 552 214" fill="none" stroke="#EE7D26" stroke-width="2.5" opacity="0.85"/>
      <path d="M 72 90 H 104 L 124 112" fill="none" stroke="#C89B74" stroke-width="1.8" opacity="0.7"/>
      <path d="M 528 90 H 496 L 476 112" fill="none" stroke="#C89B74" stroke-width="1.8" opacity="0.7"/>
      <rect x="92" y="0" width="416" height="78" fill="#EE7D26"/>
      <rect x="128" y="10" width="344" height="44" fill="#111520"/>
      <text x="300" y="39" text-anchor="middle" fill="#D4A67A" font-family="'Segoe UI', 'Arial Narrow', sans-serif" font-size="22" font-weight="600" letter-spacing="2.8">APRIO ADAM TRIANSYAH</text>
      <line x1="72" y1="134" x2="528" y2="134" stroke="#EE7D26" stroke-width="2.5"/>
      <text x="300" y="121" text-anchor="middle" fill="#C89B74" font-family="Consolas, 'Courier New', monospace" font-size="24" font-weight="600" letter-spacing="3.0">616-004116-015236</text>
      <path fill="#EE7D26" d="M 118 148 H 482 Q 514 148 514 180 V 194 Q 514 236 556 264 V 808 L 512 852 V 392 Q 512 362 482 362 H 118 Q 88 362 88 392 V 852 L 44 808 V 264 Q 86 236 86 194 V 180 Q 86 148 118 148 Z"/>
      <g transform="translate(119, 186) scale(1.32)">
        <path fill="#111520" fill-rule="evenodd" d="M 45,0 L 90,100 H 45 L 38.2,84.9 L 31.4,100 H 0 L 45,0 Z M 22.5,66.7 L 10.65,93.0 H 27.65 L 31.0,85.6 Z"/>
        <path fill="#111520" fill-rule="evenodd" d="M 141,0 L 186,100 H 141 L 134.2,84.9 L 127.4,100 H 96 L 141,0 Z M 118.5,66.7 L 106.65,93.0 H 123.65 L 127.0,85.6 Z"/>
        <polygon fill="#111520" points="150,0 190,0 190,44 169.8,44"/>
        <rect fill="#111520" x="195" y="0" width="30" height="100"/>
        <polygon fill="#111520" points="230,0 274,0 230,44"/>
      </g>
      <g clip-path="url(#tva-photo-clip)">
        {card_photo}
        <rect x="162" y="430" width="276" height="360" fill="url(#tva-photo-vig)"/>
      </g>
      <rect x="162" y="430" width="276" height="360" fill="none" stroke="#242A3A" stroke-width="1.5"/>
      <g fill="#EE7D26">
        <polygon points="108,496 126,496 126,515"/>
        <polygon points="108,521 108,540 126,540"/>
        <polygon points="108,546 126,546 126,565"/>
        <polygon points="108,571 108,590 126,590"/>
        <polygon points="108,596 126,596 126,615"/>
        <polygon points="108,621 108,640 126,640"/>
        <polygon points="108,646 126,646 126,665"/>
        <polygon points="108,671 108,690 126,690"/>
        <polygon points="108,696 126,696 126,715"/>
        <polygon points="108,721 108,740 126,740"/>
        <polygon points="474,496 492,496 492,515"/>
        <polygon points="474,521 474,540 492,540"/>
        <polygon points="474,546 492,546 492,565"/>
        <polygon points="474,571 474,590 492,590"/>
        <polygon points="474,596 492,596 492,615"/>
        <polygon points="474,621 474,640 492,640"/>
        <polygon points="474,646 492,646 492,665"/>
        <polygon points="474,671 474,690 492,690"/>
        <polygon points="474,696 492,696 492,715"/>
        <polygon points="474,721 474,740 492,740"/>
      </g>
      <rect x="290" y="834" width="20" height="66" rx="3" fill="#EE7D26"/>
      <path fill="#EE7D26" d="M 146 838 Q 146 834 150 834 H 204 L 222 848 H 254 Q 258 848 258 852 V 856 Q 258 860 254 860 H 150 Q 146 860 146 856 Z"/>
      <path fill="#EE7D26" d="M 146 876 Q 146 868 154 868 H 250 Q 258 868 258 876 V 900 H 146 Z"/>
      <path fill="#EE7D26" d="M 454 838 Q 454 834 450 834 H 396 L 378 848 H 346 Q 342 848 342 852 V 856 Q 342 860 346 860 H 450 Q 454 860 454 856 Z"/>
      <path fill="#EE7D26" d="M 454 876 Q 454 868 446 868 H 350 Q 342 868 342 876 V 900 H 454 Z"/>
    </svg>
  </g>
  <rect x="674" y="56" width="190" height="285" rx="8" fill="none" stroke="{palette['accent']}" stroke-opacity="0.55" stroke-width="1.5"/>"""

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
    <clipPath id="idcard-clip">
      <rect x="674" y="56" width="190" height="285" rx="8"/>
    </clipPath>
  </defs>

  <!-- Outer Chassis -->
  <rect x="1" y="1" width="898" height="354" rx="10" fill="{palette['bg']}" stroke="{palette['border']}" stroke-width="1.5"/>
  <rect x="1" y="1" width="898" height="354" rx="10" fill="url(#crt-scan)"/>

  <!-- Top Terminal Bar -->
  <path d="M 11 1 H 889 A 10 10 0 0 1 899 11 V 42 H 1 V 11 A 10 10 0 0 1 11 1 Z" fill="{palette['topbar']}"/>
  <line x1="1" y1="42" x2="899" y2="42" stroke="{palette['border']}" stroke-width="1"/>
  <!-- Folded-Ribbon AAT Monogram -->
  <g transform="translate(18, 13) scale(0.16)">
    <polygon fill="#8E320B" points="22.5,50 0,100 31,100 38,84.4"/>
    <polygon fill="{palette['accent']}" points="45,0 90,100 45,100 22.5,50"/>
    <polygon fill="#8E320B" points="118.5,50 96,100 127,100 134,84.4"/>
    <polygon fill="{palette['accent']}" points="141,0 186,100 141,100 118.5,50"/>
    <polygon fill="{palette['accent']}" points="150,0 190,0 190,44 169.8,44"/>
    <rect fill="{palette['accent']}" x="195" y="0" width="30" height="100"/>
    <polygon fill="{palette['accent']}" points="230,0 274,0 230,44"/>
  </g>
  <text x="72" y="25.5" class="topbar-txt" fill="{palette['text']}">AAT CHRONICLE // VARIANT DOSSIER</text>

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
  <line x1="28" y1="142" x2="634" y2="142" stroke="{palette['border_soft']}" stroke-width="1"/>
  <line x1="28" y1="142" x2="112" y2="142" stroke="{palette['accent']}" stroke-width="2"/>

  <!-- Telemetry 2x2 Grid -->
  <g transform="translate(28, 160)">
    <text x="0" y="10" class="field-label" fill="{palette['accent_soft']}">LOCATION</text>
    <text x="0" y="29" class="field-val" fill="{palette['text']}">Indonesia</text>

    <text x="320" y="10" class="field-label" fill="{palette['accent_soft']}">GITHUB UPTIME</text>
    <text x="320" y="29" class="field-val" fill="{palette['text']}">{uptime}</text>

    <text x="0" y="57" class="field-label" fill="{palette['accent_soft']}">CORE FOCUS</text>
    <text x="0" y="76" class="field-val" fill="{palette['text']}">AI Automation · LLM &amp; RAG · Web · CV</text>

    <text x="320" y="57" class="field-label" fill="{palette['accent_soft']}">TOP LANGUAGES</text>
    <text x="320" y="76" class="field-val" fill="{palette['text']}">{top_langs}</text>
  </g>

  <!-- 4-Card Phosphor Metric Strip -->
  {''.join(metric_cards)}

  {tva_id_card}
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
