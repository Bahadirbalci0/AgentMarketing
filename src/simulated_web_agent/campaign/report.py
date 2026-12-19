"""Self-contained HTML report (no internet needed), in Turkish or English."""

from __future__ import annotations

from html import escape
from typing import Any, Optional

from .interview import HORIZON_MONTHS
from .study import Study

T = {
    "tr": {
        "title": "Kampanya ve Fikir Testi Raporu",
        "panel": "Simüle müşteri paneli",
        "personas": "persona",
        "interest": "Ortalama ilgi (1-5)",
        "would_buy": "Satın alır mı?",
        "expected": "Beklenen alıcı oranı",
        "expected_note": (
            "Beklenen alıcı oranı, personaların önümüzdeki {months} ayda gerçekten satın alma olasılıklarının "
            "(0-100) ortalamasıdır. Evet / Belki / Hayır dağılımı bu olasılıklardan çekilir; personaların "
            "kendi seçtiği cevaptan değil."
        ),
        "yes": "Evet",
        "maybe": "Belki",
        "no": "Hayır",
        "summary": "Özet",
        "findings": "Bulgular",
        "recommendations": "Öneriler",
        "rec_message": "Mesaj",
        "rec_channels": "Kanallar",
        "next_steps": "Sonraki adımlar",
        "cautions": "Dikkat",
        "price": "Fiyat",
        "price_title": "Fiyat algısı",
        "price_note": (
            "Bu bölüm bir fiyat önerisi değildir. Panel, gerçek insanlarla karşılaştırdığımız testte normal fiyatları bile "
            "pahalı buldu. Rakiplerinin fiyatından başla ve birkaç fiyatı gerçek müşterilerle dene."
        ),
        "vw": "Fiyat duyarlılığı (Van Westendorp)",
        "acceptable": "Personaların kabul edilebilir bulduğu aralık",
        "ladder": "Aday fiyatlarda satın alma niyeti",
        "likely": "Muhtemelen alır (4-5/5)",
        "timing": "Satışların yoğun olduğu aylar",
        "timing_note": (
            "{shop}: Türkiye'deki mağazaların satış miktarı, ortalama bir aya göre. Kaynak: {source}, {start} – {end}. "
            "Panelin tahmini değil, resmi veridir; senin ürünün farklı olabilir."
        ),
        "timing_none": "Uygulamada bu ülke için resmi aylık satış verisi yok, bu yüzden ay gösterilmiyor.",
        "ideas": "Ürün fikri karşılaştırması",
        "idea_likelihood": "Ortalama satın alma olasılığı",
        "idea_first": "ilk sırada",
        "idea_close": "ilkine çok yakın",
        "ideas_note": (
            "Sıralamaya bak, yüzdeleri satış tahmini olarak okuma. Aynı soru biçimiyle 40 tanınmış ABD market ürününü "
            "sorduğumuzda panelin sıralaması 2.058 gerçek kişinin cevaplarına yakın çıktı; yeni ürünlerde denenmedi."
        ),
        "months": ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"],
        "concepts": "Mesaj / konsept karşılaştırması",
        "rating": "Ortalama beğeni",
        "preferred": "Tercih eden",
        "concepts_note": "Bu, panelin tercihidir; kazananı göstermez. 100 gerçek başlık testinde panel kazananı 51 kez bildi, yani şans düzeyinde. Seçenekleri gerçek kişilerle dene.",
        "channels": "Kanallar",
        "image": "Görsel testi",
        "appeal": "Ortalama beğeni (1-5)",
        "appeal_scores": "Puan dağılımı",
        "image_comments": "Görsel hakkında yorumlar",
        "segments": "Benimseme segmentine göre",
        "segment_names": {
            "innovator": "Yenilikçi",
            "early_adopter": "Erken benimseyen",
            "early_majority": "Erken çoğunluk",
            "late_majority": "Geç çoğunluk",
            "laggard": "Geride kalan",
        },
        "quotes": "Personalardan sözler",
        "hesitations": "Satın almama sebepleri",
        "custom": "Ek sorular",
        "cost": "Bu raporun maliyeti",
        "calls": "model çağrısı",
        "partial_limit": "Harcama limitine ulaşıldı; rapor toplanan cevaplardan üretildi.",
        "partial_provider": "API sağlayıcısı çağrıları reddettiği için test yarıda kaldı (örneğin kredi bitti veya anahtar geçersiz); rapor toplanan cevaplardan üretildi.",
        "shortfall": "İstenen {requested} personadan {answered} tanesi cevap verdi. Sonuçlar yalnızca bu cevaplara dayanıyor.",
        "not_enough": "Yeterli geçerli cevap yok.",
        "panel_built": "Panel nasıl kuruldu",
        "ages": "yaş",
        "gender_names": {"any": "kadın ve erkek", "female": "kadın", "male": "erkek"},
        "all_turkey": "tüm Türkiye",
        "from_audience": "hedef kitle metninden",
        "data": "Veri",
        "panel_caveat": (
            "Yaş, cinsiyet ve il Türkiye nüfusundaki paylara göre dağıtıldı; bu, müşterilerinin dağılımı değil, "
            "bir varsayımdır. Yaş ve il birbirinden bağımsız çekildi."
        ),
        "customer_type": "Müşteri tipi",
        "customer_names": {"individuals": "bireyler", "businesses": "işletmeler", "both": "bireyler ve işletmeler"},
        "split": "{individuals} birey, {businesses} işletme",
        "individuals": "Bireyler",
        "businesses": "İşletmeler",
        "all_sectors": "tüm sektörler",
        "business_caveat": (
            "Sektör ve çalışan sayısı Türkiye'deki girişim sayılarına göre dağıtıldı. İl bazında firma verisi olmadığı "
            "için iller yaklaşık olarak nüfus payına göre çekildi. Personanın firmadaki rolü (sahip, satın alma, kullanıcı) büyüklüğe göre "
            "varsayılan ağırlıklarla seçildi."
        ),
        "business_hints": (
            "Bu ülke için resmi işletme verisi yok: sektör ve büyüklük dağılımı yalnızca modele verilen ipuçlarından gelir."
        ),
        "disclaimer": (
            "Bu sonuçlar yapay zekâ personalarından gelir, gerçek müşterilerden değil. "
            "Simüle paneller genellikle gerçek insanlardan daha olumlu ve daha az çeşitli cevap verir: "
            "satın alma niyetini bir üst sınır olarak oku. Raporu fikirleri hızlı ve ucuza elemek ve "
            "gerçek müşterilerle neyi test edeceğine karar vermek için kullan."
        ),
    },
    "en": {
        "title": "Campaign and Idea Test Report",
        "panel": "Simulated customer panel",
        "personas": "personas",
        "interest": "Average interest (1-5)",
        "would_buy": "Would buy?",
        "expected": "Expected buyers",
        "expected_note": (
            "Expected buyers is the average of the personas' chance (0-100) of actually buying within "
            "{months} months. The Yes / Maybe / No split is drawn from those chances, not taken from the "
            "personas' own pick."
        ),
        "yes": "Yes",
        "maybe": "Maybe",
        "no": "No",
        "summary": "Summary",
        "findings": "Findings",
        "recommendations": "Recommendations",
        "rec_message": "Message",
        "rec_channels": "Channels",
        "next_steps": "Next steps",
        "cautions": "Cautions",
        "price": "Price",
        "price_title": "How personas see the price",
        "price_note": (
            "This section is not a price recommendation. Compared with real people in our test, the panel found even normal "
            "prices too high. Start from your competitors' prices and try a few with real customers."
        ),
        "vw": "Price sensitivity (Van Westendorp)",
        "acceptable": "Range the personas find acceptable",
        "ladder": "Purchase intent at candidate prices",
        "likely": "Likely to buy (4-5/5)",
        "timing": "Busiest sales months",
        "timing_note": (
            "{shop}: sales volume of shops in Turkey compared with an average month. Source: {source}, {start} – {end}. "
            "This is official data, not the panel's guess; your product may differ."
        ),
        "timing_none": "The app has no official monthly sales data for this country, so no month is shown.",
        "ideas": "Product idea comparison",
        "idea_likelihood": "Average purchase likelihood",
        "idea_first": "first",
        "idea_close": "very close to the first",
        "ideas_note": (
            "Look at the order; do not read the percentages as a sales forecast. Asked the same way about 40 well-known US "
            "grocery products, the panel's order came close to the answers of 2,058 real people; new products were not tested."
        ),
        "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "concepts": "Message / concept comparison",
        "rating": "Average appeal",
        "preferred": "Preferred by",
        "concepts_note": "This is the panel's preference, not the winner. On 100 real headline tests the panel picked the winner 51 times, the same as chance. Try the options with real people.",
        "channels": "Channels",
        "image": "Visual test",
        "appeal": "Average appeal (1-5)",
        "appeal_scores": "Score distribution",
        "image_comments": "Comments on the visual",
        "segments": "By adopter segment",
        "segment_names": {
            "innovator": "Innovator",
            "early_adopter": "Early adopter",
            "early_majority": "Early majority",
            "late_majority": "Late majority",
            "laggard": "Laggard",
        },
        "quotes": "What personas said",
        "hesitations": "Reasons not to buy",
        "custom": "Extra questions",
        "cost": "Cost of this report",
        "calls": "model calls",
        "partial_limit": "The spending limit was reached; the report uses the answers collected so far.",
        "partial_provider": "The test stopped early because the API provider refused the calls (for example, the credit ran out or the key is invalid); the report uses the answers collected so far.",
        "shortfall": "{answered} of the {requested} personas requested gave an answer. The results rest on those answers only.",
        "not_enough": "Not enough valid answers.",
        "panel_built": "How the panel was built",
        "ages": "years",
        "gender_names": {"any": "women and men", "female": "women", "male": "men"},
        "all_turkey": "all of Turkey",
        "from_audience": "from the audience text",
        "data": "Data",
        "panel_caveat": (
            "Age, gender and province follow national population shares in Turkey; that is an assumption, "
            "not your customers' distribution. Age and province were drawn independently."
        ),
        "customer_type": "Customer type",
        "customer_names": {"individuals": "individuals", "businesses": "businesses", "both": "individuals and businesses"},
        "split": "{individuals} individuals, {businesses} businesses",
        "individuals": "Individuals",
        "businesses": "Businesses",
        "all_sectors": "all sectors",
        "business_caveat": (
            "Sector and number of employees follow the number of enterprises in Turkey; with no firm-by-province data, "
            "the province follows population shares as an approximation. The persona's role in the firm (owner, "
            "purchasing, user) uses assumed weights by size."
        ),
        "business_hints": (
            "There is no official business data for this country: the sector and size spread come only from hints given to the model."
        ),
        "disclaimer": (
            "These results come from AI personas, not real customers. Simulated panels are usually "
            "more positive and less varied than real people: read purchase intent as an upper bound. "
            "Use this report to screen ideas quickly and cheaply and to decide what to test with real customers."
        ),
    },
}

CHANNEL_NAMES = {
    "tr": {
        "instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube", "x_twitter": "X (Twitter)",
        "linkedin": "LinkedIn", "search_engine": "Arama motoru", "marketplace": "E-ticaret pazaryeri",
        "friends_family": "Arkadaş / aile", "influencer": "Influencer", "email": "E-posta", "tv": "TV",
        "outdoor": "Açık hava", "in_store": "Mağaza", "other": "Diğer",
    },
    "en": {
        "instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube", "x_twitter": "X (Twitter)",
        "linkedin": "LinkedIn", "search_engine": "Search engine", "marketplace": "Marketplace",
        "friends_family": "Friends / family", "influencer": "Influencer", "email": "Email", "tv": "TV",
        "outdoor": "Outdoor", "in_store": "In store", "other": "Other",
    },
}  # fmt: skip

CSS = """
:root{--ink:#1b1f24;--muted:#5d6670;--line:#e3e6ea;--bg:#f7f8fa;--accent:#2f6f5e;--accent2:#c2702b;--card:#fff}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:980px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:0 0 12px}h3{font-size:15px;margin:16px 0 8px}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:20px;margin:16px 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}.kpi b{display:block;font-size:24px}
.note{background:#fff7ea;border:1px solid #f0d9b5;border-radius:10px;padding:12px 16px;font-size:14px}
.warn{background:#fdecec;border-color:#f3c2c2}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600}.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.bar{height:10px;background:var(--accent);border-radius:5px}.bartrack{background:#eef0f2;border-radius:5px;min-width:120px}
ul{margin:6px 0 0 18px;padding:0}li{margin:3px 0}
blockquote{margin:8px 0;padding:8px 12px;border-left:3px solid var(--line);background:#fafbfc}
.pill{display:inline-block;font-size:12px;padding:1px 8px;border-radius:10px;background:#eef3f1;color:var(--accent);margin-left:6px}
.visual{display:grid;grid-template-columns:minmax(0,260px) 1fr;gap:20px}.visual img{max-width:100%;border:1px solid var(--line);border-radius:8px}@media(max-width:720px){.visual{grid-template-columns:1fr}}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:720px){.grid2{grid-template-columns:1fr}}
svg text{font:11px system-ui,sans-serif;fill:#5d6670}
.print{float:right;font:inherit;font-size:13px;padding:6px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--accent);cursor:pointer}
@page{margin:14mm}
@media print{
body{background:#fff;font-size:12px}main{max-width:none;padding:0}
.print{display:none}
.card,.kpi{border-color:#ccc;box-shadow:none}
.card,.kpi,.note,blockquote,tr,svg,h2,h3{break-inside:avoid}h2,h3{break-after:avoid}
*{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
"""

PRINT_LABEL = {"tr": "PDF olarak kaydet", "en": "Save as PDF"}


def print_button(lang: str) -> str:
    """Button that opens the browser's print dialog, where "Save as PDF" is one of the targets."""
    return f"<button class='print' type='button' onclick='window.print()'>{escape(PRINT_LABEL[lang])}</button>"


def _pct(x: Optional[float]) -> str:
    return "–" if x is None else f"%{round(x * 100)}"


def _pct_en(x: Optional[float]) -> str:
    return "–" if x is None else f"{round(x * 100)}%"


def _money(x: Optional[float], cur: str) -> str:
    if x is None:
        return "–"
    cur = escape(cur)
    return f"{x:,.0f} {cur}" if x >= 100 else f"{x:,.2f} {cur}"


def _unique(items: list[str]) -> list[str]:
    seen, out = set(), []
    for x in items:
        key = " ".join(x.lower().split())
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def _bar_rows(rows: list[tuple[str, float, str]]) -> str:
    out = []
    top = max((v for _, v, _ in rows), default=0) or 1
    for label, value, text in rows:
        out.append(
            f"<tr><td>{escape(label)}</td><td style='width:55%'><div class='bartrack'>"
            f"<div class='bar' style='width:{max(value / top * 100, 1):.1f}%'></div></div></td>"
            f"<td class='num'>{escape(text)}</td></tr>"
        )
    return "<table>" + "".join(out) + "</table>"


def _vw_svg(vw: dict, t: dict, cur: str) -> str:
    c = vw["curves"]
    xs = c["price"]
    w, h, pad = 640, 240, 36
    lo, hi = xs[0], xs[-1]

    def X(v):
        return pad + (v - lo) / (hi - lo) * (w - 2 * pad)

    def Y(v):
        return h - pad + 0 - v * (h - 2 * pad)

    series = [
        ("too_cheap", "#7aa6c2", "Too cheap" if t is T["en"] else "Fazla ucuz"),
        ("not_cheap", "#2f6f5e", "Not cheap" if t is T["en"] else "Ucuz değil"),
        ("not_expensive", "#c2702b", "Not expensive" if t is T["en"] else "Pahalı değil"),
        ("too_expensive", "#b23b3b", "Too expensive" if t is T["en"] else "Fazla pahalı"),
    ]
    parts = [f"<svg viewBox='0 0 {w} {h}' width='100%' role='img' aria-label='{escape(t['vw'])}'>"]
    parts.append(f"<line x1='{pad}' y1='{h - pad}' x2='{w - pad}' y2='{h - pad}' stroke='#ccd'/>")
    for frac in (0, 0.5, 1):
        parts.append(f"<text x='4' y='{Y(frac) + 4:.0f}'>{round(frac * 100)}%</text>")
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        parts.append(f"<text x='{X(v) - 14:.0f}' y='{h - 12}'>{v:,.0f}</text>")
    if vw.get("marginal_cheapness") and vw.get("marginal_expensiveness"):
        a, b = X(vw["marginal_cheapness"]), X(vw["marginal_expensiveness"])
        parts.append(f"<rect x='{a:.1f}' y='{pad}' width='{max(b - a, 1):.1f}' height='{h - 2 * pad}' fill='#2f6f5e' opacity='0.08'/>")
    for key, color, _ in series:
        pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, c[key]))
        parts.append(f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2'/>")
    lx = pad
    for _, color, label in series:
        parts.append(f"<rect x='{lx}' y='6' width='10' height='10' fill='{color}'/><text x='{lx + 14}' y='15'>{escape(label)}</text>")
        lx += 130
    parts.append(f"<text x='{w - pad - 40}' y='{h - 24}'>{escape(cur)}</text></svg>")
    return "".join(parts)


def _panel_line(spec: dict, t: dict, lang: str) -> str:
    """How the panel was built: customer type, then the consumer demographics
    and the business draw, each with its sources and caveat."""
    kind = spec.get("customer_type", "individuals")
    head = f"{t['customer_type']}: {t['customer_names'][kind]}"
    if kind == "both":
        head += f" ({t['split'].format(**spec['split'])})"
    out = [f"{head}."]
    if "age_min" in spec:
        line = _people_line(spec, t)
        out.append(f"{t['individuals']}: {line}" if kind == "both" else line)
    if "business" in spec:
        out.append(f"{t['businesses']}: {_business_line(spec['business'], t, lang)}")
    return f"<p class='muted'><b>{escape(t['panel_built'])}:</b> {escape(' '.join(out))}</p>"


def _business_line(b: dict, t: dict, lang: str) -> str:
    if not b["official"]:
        return t["business_hints"]
    sectors = ", ".join(tr if lang == "tr" else en for _, tr, en in b["sectors"]) or t["all_sectors"]
    if b["from_audience"]:
        sectors += f" ({t['from_audience']})"
    where = ", ".join(b["cities"]) or t["all_turkey"]
    sources = "; ".join(f"{s['label']} ({s['reference_date']})" for s in b["sources"])
    return f"{sectors} · {where}. {t['data']}: {sources}. {t['business_caveat']}"


def _people_line(spec: dict, t: dict) -> str:
    parts = {
        "age": f"{spec['age_min']}–{spec['age_max']} {t['ages']}",
        "gender": t["gender_names"][spec["gender"]],
        "cities": ", ".join(spec["cities"]) or t["all_turkey"],
    }
    for key in spec.get("from_audience", []):
        parts[key] += f" ({t['from_audience']})"
    sources = "; ".join(f"{s['label']} ({s['reference_date']})" for s in spec.get("sources", []))
    return f"{' · '.join(parts.values())}. {t['data']}: {sources}. {t['panel_caveat']}"


def render_report(
    study: Study,
    stats: dict[str, Any],
    summary: dict[str, Any],
    personas: list[dict],
    answers: list[dict],
    usage: dict,
    partial_kind: Optional[str] = None,
    image_uri: Optional[str] = None,
    panel_spec: Optional[dict] = None,
) -> str:
    lang = study.language
    t = T[lang]
    pct = _pct if lang == "tr" else _pct_en
    cur = study.currency
    h: list[str] = []
    h.append(f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'>")
    h.append("<meta name='viewport' content='width=device-width,initial-scale=1'>")
    h.append(f"<title>{escape(t['title'])}: {escape(study.product_name)}</title><style>{CSS}</style></head><body><main>")
    h.append(print_button(lang))
    h.append(f"<h1>{escape(study.product_name)}</h1>")
    h.append(f"<div class='muted'>{escape(t['title'])} · {escape(t['panel'])}: {stats['n']} {t['personas']} · {escape(study.country)}</div>")
    h.append(f"<p class='note'>{escape(t['disclaimer'])}</p>")
    if panel_spec:
        h.append(_panel_line(panel_spec, t, lang))
    if partial_kind:
        h.append(f"<p class='note warn'>{escape(t['partial_' + partial_kind])}</p>")
    if stats["n"] < study.personas:
        text = t["shortfall"].format(answered=stats["n"], requested=study.personas)
        h.append(f"<p class='note warn'>{escape(text)}</p>")
    if not stats["n"]:
        h.append(f"<p class='card'>{escape(t['not_enough'])}</p></main></body></html>")
        return "".join(h)

    wb = stats["would_buy"]
    h.append("<div class='kpis'>")
    h.append(f"<div class='kpi'>{escape(t['interest'])}<b>{stats['interest_mean']:.1f}</b></div>" if stats.get("interest_mean") else "")
    if stats.get("expected_buyers") is not None:
        h.append(f"<div class='kpi'>{escape(t['expected'])}<b>{pct(stats['expected_buyers'])}</b></div>")
    for k in ("yes", "maybe", "no"):
        h.append(f"<div class='kpi'>{escape(t['would_buy'])} {escape(t[k])}<b>{pct(wb[k])}</b></div>")
    h.append("</div>")
    if stats.get("expected_buyers") is not None:
        h.append(f"<p class='muted'>{escape(t['expected_note'].format(months=HORIZON_MONTHS))}</p>")

    if summary and "error" not in summary:
        h.append(f"<section class='card'><h2>{escape(t['summary'])}</h2>")
        if summary.get("headline"):
            h.append(f"<p><b>{escape(str(summary['headline']))}</b></p>")
        if summary.get("findings"):
            h.append(f"<h3>{escape(t['findings'])}</h3><ul>" + "".join(f"<li>{escape(str(x))}</li>" for x in summary["findings"]) + "</ul>")
        rec = summary.get("recommendations") or {}
        if any(rec.get(key) for key in ("message", "channels")):
            h.append(f"<h3>{escape(t['recommendations'])}</h3><table>")
            for key in ("message", "channels"):
                if rec.get(key):
                    h.append(f"<tr><th style='width:22%'>{escape(t['rec_' + key])}</th><td>{escape(str(rec[key]))}</td></tr>")
            h.append("</table>")
        for key in ("next_steps", "cautions"):
            if summary.get(key):
                h.append(f"<h3>{escape(t[key])}</h3><ul>" + "".join(f"<li>{escape(str(x))}</li>" for x in summary[key]) + "</ul>")
        h.append("</section>")

    ideas = stats.get("ideas")
    if ideas:
        h.append(f"<section class='card'><h2>{escape(t['ideas'])}</h2><table><tr><th></th><th class='num'>{escape(t['idea_likelihood'])}</th></tr>")
        for i, r in enumerate(ideas):
            label = t["idea_first"] if i == 0 else t["idea_close"] if r["close_to_first"] else ""
            pill = f"<span class='pill'>{escape(label)}</span>" if label else ""
            h.append(f"<tr><td>{i + 1}. {escape(r['text'])}{pill}</td><td class='num'>{pct(r['likelihood'])}</td></tr>")
        h.append(f"</table><p class='muted'>{escape(t['ideas_note'])}</p></section>")

    price = stats.get("price")
    if price:
        h.append(f"<section class='card'><h2>{escape(t['price_title'])}</h2><p class='note'>{escape(t['price_note'])}</p>")
        vw = price.get("van_westendorp")
        if vw:
            h.append(f"<h3>{escape(t['vw'])}</h3>")
            h.append(f"<p>{escape(t['acceptable'])}: <b>{_money(vw['marginal_cheapness'], cur)} – {_money(vw['marginal_expensiveness'], cur)}</b></p>")
            h.append(_vw_svg(vw, t, cur))
        if price.get("ladder"):
            h.append(f"<h3>{escape(t['ladder'])}</h3><table><tr><th>{escape(t['price'])}</th><th class='num'>{escape(t['likely'])}</th></tr>")
            for r in price["ladder"]:
                h.append(f"<tr><td>{_money(r['price'], cur)}</td><td class='num'>{pct(r['likely_share'])}</td></tr>")
            h.append("</table>")
        h.append("</section>")

    if study.ask_timing:
        timing = stats.get("timing")
        h.append(f"<section class='card'><h2>{escape(t['timing'])}</h2>")
        if timing:
            rows = [(t["months"][m - 1], v, ("+" if v >= 1 else "−") + pct(abs(v - 1))) for m, v in timing["months"].items()]
            start, end = timing["period"]
            note = t["timing_note"].format(shop=timing["shop"][lang], source=timing["source"], start=start, end=end)
            h.append(f"{_bar_rows(rows)}<p class='muted'>{escape(note)}</p>")
        else:
            h.append(f"<p class='muted'>{escape(t['timing_none'])}</p>")
        h.append("</section>")

    if stats.get("concepts"):
        h.append(f"<section class='card'><h2>{escape(t['concepts'])}</h2><table><tr><th></th><th class='num'>{escape(t['rating'])}</th><th class='num'>{escape(t['preferred'])}</th></tr>")
        for c in sorted(stats["concepts"], key=lambda c: -(c["preferred_share"] or 0)):
            rating = f"{c['mean_rating']:.2f}" if c["mean_rating"] is not None else "–"
            h.append(f"<tr><td>{escape(c['text'])}</td><td class='num'>{rating}</td><td class='num'>{pct(c['preferred_share'])}</td></tr>")
        h.append(f"</table><p class='muted'>{escape(t['concepts_note'])}</p></section>")

    visual = stats.get("image")
    if visual and visual["n"]:
        rows = [(f"{s}/5", v, pct(v)) for s, v in sorted(visual["appeal"].items(), reverse=True)]
        comments = _unique([a["image_reaction"]["comment"] for a in answers if (a.get("image_reaction") or {}).get("comment")])[:6]
        img = f"<img src='{escape(image_uri)}' alt='{escape(t['image'])}'>" if image_uri else ""
        h.append(f"<section class='card'><h2>{escape(t['image'])}</h2><div class='visual'><div>{img}</div><div>")
        h.append(f"<div class='kpi'>{escape(t['appeal'])}<b>{visual['appeal_mean']:.1f}</b></div>")
        h.append(f"<h3>{escape(t['appeal_scores'])}</h3>{_bar_rows(rows)}</div></div>")
        if comments:
            h.append(f"<h3>{escape(t['image_comments'])}</h3><ul>" + "".join(f"<li>{escape(c)}</li>" for c in comments) + "</ul>")
        h.append("</section>")

    h.append("<div class='grid2'>")
    if stats.get("channels"):
        names = CHANNEL_NAMES[lang]
        rows = [(names.get(k, k), v, pct(v)) for k, v in stats["channels"].items()]
        h.append(f"<section class='card'><h2>{escape(t['channels'])}</h2>{_bar_rows(rows)}</section>")
    if stats.get("by_segment"):
        order = ["innovator", "early_adopter", "early_majority", "late_majority", "laggard"]
        rows = []
        for s in order:
            if s in stats["by_segment"]:
                v = stats["by_segment"][s]
                rows.append((f"{t['segment_names'][s]} (n={v['n']})", v["yes"], f"{t['yes']} {pct(v['yes'])}"))
        h.append(f"<section class='card'><h2>{escape(t['segments'])}</h2>{_bar_rows(rows)}</section>")
    h.append("</div>")

    quotes = [(p, a) for p, a in zip(personas, answers) if a.get("quote")][:8]
    if quotes:
        h.append(f"<section class='card'><h2>{escape(t['quotes'])}</h2>")
        for p, a in quotes:
            who = ", ".join(str(x) for x in (p.get("name"), p.get("age"), p.get("occupation")) if x)
            h.append(f"<blockquote>“{escape(a['quote'])}”<div class='muted'>{escape(who)} · {escape(t['segment_names'].get(p.get('segment'), ''))} · {escape(t.get(a.get('would_buy') or '', '') or '')}</div></blockquote>")
        h.append("</section>")

    hes = _unique([a["hesitation"] for a in answers if a.get("hesitation")])[:12]
    if hes:
        h.append(f"<section class='card'><h2>{escape(t['hesitations'])}</h2><ul>" + "".join(f"<li>{escape(x)}</li>" for x in hes) + "</ul></section>")

    if study.custom_questions:
        h.append(f"<section class='card'><h2>{escape(t['custom'])}</h2>")
        for i, q in enumerate(study.custom_questions):
            replies = [a["custom"].get(f"q{i + 1}") for a in answers if a.get("custom")]
            replies = _unique([r for r in replies if r])[:8]
            h.append(f"<h3>{escape(q)}</h3><ul>" + "".join(f"<li>{escape(r)}</li>" for r in replies) + "</ul>")
        h.append("</section>")

    tot = usage.get("total", {})
    cost = f"${tot.get('cost_usd', 0):.4f}" if tot.get("cost_known", True) else "?"
    h.append(f"<p class='muted'>{escape(t['cost'])}: {cost} · {tot.get('calls', 0)} {escape(t['calls'])}</p>")
    h.append("</main></body></html>")
    return "".join(h)
