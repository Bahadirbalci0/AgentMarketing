"use strict";

const I18N = {
  tr: {
    tagline: "yapay zekâ müşteri paneliyle fikrini test et",
    tab_campaign: "Kampanya / Fikir", tab_site: "Site testi", tab_reports: "Raporlar", tab_settings: "Ayarlar",
    openai_note: " · OpenAI, rutin çağrılarda varsayılan Claude kurulumundan yaklaşık 10 kat pahalıdır.",
    nokey: "Başlamak için seçili sağlayıcının API anahtarını ekle.", nokey_link: "Ayarlar",
    campaign_title: "Kampanya ve fikir testi",
    campaign_lead: "Ürününü ya da kampanyanı ve hedef kitleni anlat. Yapay zekâ personalarından oluşan bir panel ilgisini, itirazlarını, mesajlar ve kanallar hakkındaki görüşünü söyler; sonunda bir rapor alırsın.",
    f_product: "Ürün / kampanya adı", ph_product: "Örn. Aylık kahve aboneliği",
    f_category: "Kategori", ph_category: "Örn. yiyecek-içecek",
    f_description: "Ne sunuyorsun?", ph_description: "Ürünü veya kampanyayı birkaç cümleyle anlat: ne, kime, neden farklı.",
    f_audience: "Hedef kitle", ph_audience: "Örn. İstanbul'da yaşayan, 25-40 yaş arası, evden çalışan beyaz yakalılar",
    f_country: "Ülke", f_currency: "Para birimi", f_personas: "Persona sayısı",
    questions: "Neleri soralım?",
    m_ideas: "Ürün fikirlerini karşılaştır", m_ideas_hint: "hangisi daha çok alıcı bulur: panel her fikre satın alma olasılığı verir",
    f_ideas: "Her satıra bir fikir (2-8); varsa fiyatını da yaz", ph_ideas: "Aylık filtre kahve aboneliği, 2 paket, 349 TL\nTek kullanımlık soğuk demleme seti, 10 adet, 199 TL\nHediye kahve kutusu, 3 çeşit, 449 TL",
    m_price: "Fiyat algısı", m_price_hint: "personalar fiyatı nasıl görüyor; fiyat önerisi değildir",
    f_prices: "Aday fiyatlar (isteğe bağlı, virgülle)", ph_prices: "149, 199, 249",
    m_timing: "Yoğun satış ayları", m_timing_hint: "resmi satış verisinden (yalnızca Türkiye), panelden değil",
    f_shop: "Ne tür bir mağaza?", shop_all: "Genel perakende", shop_food: "Gıda ve içecek", shop_clothes: "Giyim ve ayakkabı", shop_home: "Ev eşyası ve mobilya", shop_tech: "Bilgisayar ve telefon", shop_books: "Kitap, kırtasiye, spor ve oyuncak", shop_health: "Eczane ve kozmetik", shop_online: "İnternetten satış",
    m_concepts: "Mesaj / konsept karşılaştırması", m_concepts_hint: "panel hangi slogan, teklif veya konsepti tercih ediyor; gerçek kazananı göstermez",
    f_concepts: "Her satıra bir seçenek (2-5)", ph_concepts: "Her sabah taze kahve\nKahvecide ödediğinin yarısına\nYerel kavurmacıları destekle",
    m_channels: "Kanallar", m_channels_hint: "insanlar bunu nerede görür, nereden alır",
    m_image: "Görsel (isteğe bağlı)", m_image_hint: "reklam, ambalaj, logo, afiş: personalar görsele de puan verir (PNG, JPEG, WebP, GIF; en fazla 5 MB)",
    m_custom: "Kendi soruların", f_custom: "Her satıra bir soru (en fazla 5)", ph_custom: "Bunu hediye olarak alır mısın?",
    f_budget: "Harcama limiti ($)", run: "Testi başlat",
    est: (e) => `Tahmini maliyet: ~$${e.expected} (aralık $${e.low}–$${e.high})`,
    site_title: "Site / sayfa testi",
    site_lead: "Personalar sayfanı gerçek bir tarayıcıda gezer ve verdiğin görevi yapmaya çalışır. Rapor nerede takıldıklarını ve ne düşündüklerini gösterir.",
    f_url: "Sayfa adresi", f_task: "Görev", ph_task: "Örn. Bültene kayıt ol, en ucuz paketi sepete ekle",
    f_steps: "Persona başına en fazla adım",
    permission: "Bu sayfa benim ya da test etmek için iznim var.",
    f_age_min: "En düşük yaş", f_age_max: "En yüksek yaş", f_gender: "Cinsiyet", g_any: "Hepsi", g_female: "Kadın", g_male: "Erkek",
    f_cities: "İller (isteğe bağlı, virgülle)", ph_cities: "boş = tüm Türkiye",
    f_customers: "Müşterilerin kim?", c_individuals: "Bireyler", c_businesses: "İşletmeler", c_both: "İkisi de",
    c_hint_individuals: "Tüketiciler: Türkiye'de yaş, cinsiyet ve il TÜİK nüfus verisine göre dağıtılır.",
    c_hint_businesses: "Firmalardaki karar vericiler; sektör ve büyüklük resmi girişim sayılarından. Sektörü hedef kitlede yaz (örn. e-ticaret satıcıları, üreticiler). Yaş ve cinsiyet filtresi uygulanmaz.",
    c_hint_both: "Örn. bir lojistik sitesi: satıcılar işletme, paketi alanlar bireydir. Panel yarı yarıya bölünür.",
    reports_title: "Raporlar", no_reports: "Henüz rapor yok.",
    settings_title: "Ayarlar",
    key_help: "Kampanya ve site testleri için bir model sağlayıcısı seç.",
    key_step1: "API anahtarını platform.claude.com veya platform.openai.com üzerinden oluştur.",
    key_step2: "Aşağıdan sağlayıcını seç.",
    key_step3: "Anahtarını yapıştır ve kaydet. Kayıtlı anahtarı kullanmak için alanı boş bırak.",
    provider: "Sağlayıcı", api_key: "API anahtarı", save: "Kaydet", key_set: (h) => `Kayıtlı anahtar: ${h}`, key_none: "Kayıtlı anahtar yok.",
    key_privacy: "Anahtar bu bilgisayardaki .env dosyasında saklanır ve yalnızca ilgili sağlayıcıya gönderilir.",
    running: "Çalışıyor…", done: "Tamamlandı", failed: "Hata",
    phases: { personas: "Personalar oluşturuluyor", interviews: "Personalarla görüşülüyor", sessions: "Personalar siteyi geziyor", debrief: "Personalardan geri bildirim alınıyor", summary: "Özet yazılıyor", done: "Rapor hazır" },
    open_report: "Raporu yeni sekmede aç", cost: (c) => `Maliyet: $${c.toFixed(4)}`,
    partial: "Harcama limitine ulaşıldı, rapor toplanan cevaplardan üretildi.",
    partial_provider: "API sağlayıcısı çağrıları reddetti, test yarıda kaldı. Rapor toplanan cevaplardan üretildi.",
    shortfall: "Cevap veren persona:",
    busy: "Şu anda başka bir test çalışıyor.", no_key_err: "Önce Ayarlar'dan API anahtarını ekle.",
    kind_campaign: "kampanya", kind_site: "site",
    tpl: "Şablon", tpl_blank: "Boş",
    tpl_compare: "Ürün fikirlerini karşılaştır", tpl_compare_d: "2-8 fikri satın alma olasılığına göre sıralar. Yukarıya genel olarak ne satmak istediğini, aşağıya fikirlerini yaz.",
    tpl_compare_q: "Böyle bir ürünü almaktan seni ne alıkoyar?",
    tpl_idea: "Yeni ürün fikri", tpl_idea_d: "İlgi, fiyat algısı, yoğun satış ayları ve kanallar; ayrıca bugünkü alternatifler ve denemeye engel olanlar.",
    tpl_idea_q: "Bu ihtiyacı bugün nasıl karşılıyorsun?\nBunu denemekten seni ne alıkoyar?",
    tpl_pricing: "Fiyat algısı", tpl_pricing_d: "Personalar fiyatı nasıl görüyor ve neyle karşılaştırıyor. Fiyat önerisi vermez.",
    tpl_pricing_q: "Bu fiyatı neyle karşılaştırırsın?\nBu fiyata neyin dahil olmasını beklersin?",
    tpl_timing: "Kampanya zamanlaması", tpl_timing_d: "Resmi veriye göre satışların yoğun olduğu aylar ve panelin kullandığı kanallar.",
    tpl_timing_q: "Ne tür bir teklif ya da an seni hemen harekete geçirir?",
    tpl_name: "İsim veya slogan testi", tpl_name_d: "2-5 isim veya sloganı karşılaştır; seçeneklerini aşağıya her satıra bir tane yaz.",
    tpl_name_q: "Hangisini bir arkadaşına anlatmak en kolay?",
    chat_open: "Personalarla konuş", chat_title: "Personalarla konuş", chat_close: "Kapat", chat_back: "← Personalar", chat_send: "Gönder", chat_ph: "Örn. Neden pahalı buldun?", chat_note: "Bunlar gerçek kişiler değil, yapay zekâ personaları; cevaplar simülasyondur.", chat_empty: "Bu çalışmada konuşulabilecek persona yok.", chat_wb: { yes: "alır", maybe: "belki", no: "almaz" }, chat_cost: (last, total) => `Son cevap: $${last.toFixed(4)} · sohbet toplamı: $${total.toFixed(4)}`, chat_thinking: "Yazıyor…",
  },
  en: {
    tagline: "test your idea with an AI customer panel",
    tab_campaign: "Campaign / Idea", tab_site: "Site test", tab_reports: "Reports", tab_settings: "Settings",
    openai_note: " · For routine calls, OpenAI costs about 10x the default Claude setup.",
    nokey: "Add an API key for the selected provider to get started.", nokey_link: "Settings",
    campaign_title: "Campaign and idea test",
    campaign_lead: "Describe your product or campaign and your audience. A panel of AI personas tells you how interested it is, what holds it back, and what it thinks of your messages and channels, and you get a report.",
    f_product: "Product / campaign name", ph_product: "e.g. Monthly coffee subscription",
    f_category: "Category", ph_category: "e.g. food and drink",
    f_description: "What do you offer?", ph_description: "Describe it in a few sentences: what, for whom, why it is different.",
    f_audience: "Target audience", ph_audience: "e.g. Remote office workers aged 25-40 living in London",
    f_country: "Country", f_currency: "Currency", f_personas: "Number of personas",
    questions: "What should we ask?",
    m_ideas: "Compare product ideas", m_ideas_hint: "which one finds more buyers: the panel gives each idea a purchase likelihood",
    f_ideas: "One idea per line (2-8); add its price if you have one", ph_ideas: "Monthly filter coffee subscription, 2 packs, $15\nCold brew set, 10 single-use bags, $9\nCoffee gift box, 3 kinds, $19",
    m_price: "Price perception", m_price_hint: "how personas see the price; not a price recommendation",
    f_prices: "Candidate prices (optional, comma separated)", ph_prices: "9, 12, 15",
    m_timing: "Busiest sales months", m_timing_hint: "from official sales data (Turkey only), not from the panel",
    f_shop: "What type of shop?", shop_all: "Retail in general", shop_food: "Food and drink", shop_clothes: "Clothing and shoes", shop_home: "Household goods and furniture", shop_tech: "Computers and phones", shop_books: "Books, stationery, sports and toys", shop_health: "Pharmacy and cosmetics", shop_online: "Online shops",
    m_concepts: "Message / concept comparison", m_concepts_hint: "which slogan, offer or concept the panel prefers; not the real-world winner",
    f_concepts: "One option per line (2-5)", ph_concepts: "Fresh coffee every morning\nHalf what you pay at the café\nSupport local roasters",
    m_channels: "Channels", m_channels_hint: "where people would notice and buy this",
    m_image: "Image (optional)", m_image_hint: "ad, packaging, logo, poster: personas also rate the visual (PNG, JPEG, WebP, GIF; up to 5 MB)",
    m_custom: "Your own questions", f_custom: "One question per line (up to 5)", ph_custom: "Would you buy this as a gift?",
    f_budget: "Spending limit ($)", run: "Start test",
    est: (e) => `Estimated cost: ~$${e.expected} (range $${e.low}–$${e.high})`,
    site_title: "Site / page test",
    site_lead: "Personas use your page in a real browser and try to complete the task you give them. The report shows where they got stuck and what they thought.",
    f_url: "Page address", f_task: "Task", ph_task: "e.g. Sign up for the newsletter, add the cheapest plan to the cart",
    f_steps: "Max steps per persona",
    permission: "This page is mine or I have permission to test it.",
    f_age_min: "Min age", f_age_max: "Max age", f_gender: "Gender", g_any: "Any", g_female: "Women", g_male: "Men",
    f_cities: "Cities (optional, comma separated)", ph_cities: "empty = all of Turkey",
    f_customers: "Who are your customers?", c_individuals: "Individuals", c_businesses: "Businesses", c_both: "Both",
    c_hint_individuals: "Consumers: in Turkey, age, gender and province follow TÜİK population data.",
    c_hint_businesses: "Decision-makers in firms; sector and size follow official enterprise counts. Name the sector in the audience (e.g. online sellers, manufacturers). Age and gender filters do not apply.",
    c_hint_both: "E.g. a logistics site: sellers are businesses, parcel recipients are individuals. The panel is split half and half.",
    reports_title: "Reports", no_reports: "No reports yet.",
    settings_title: "Settings",
    key_help: "Choose a model provider for campaign and site tests.",
    key_step1: "Create an API key at platform.claude.com or platform.openai.com.",
    key_step2: "Select your provider below.",
    key_step3: "Paste your key and save. Leave the field blank to reuse a saved key.",
    provider: "Provider", api_key: "API key", save: "Save", key_set: (h) => `Saved key: ${h}`, key_none: "No key saved.",
    key_privacy: "The key is saved in the local .env file and sent to its provider.",
    running: "Running…", done: "Done", failed: "Error",
    phases: { personas: "Creating personas", interviews: "Interviewing personas", sessions: "Personas are using the site", debrief: "Collecting feedback", summary: "Writing the summary", done: "Report ready" },
    open_report: "Open report in a new tab", cost: (c) => `Cost: $${c.toFixed(4)}`,
    partial: "The spending limit was reached; the report uses the answers collected so far.",
    partial_provider: "The API provider refused the calls, so the test stopped early. The report uses the answers collected so far.",
    shortfall: "Personas that answered:",
    busy: "Another test is running.", no_key_err: "Add your API key in Settings first.",
    kind_campaign: "campaign", kind_site: "site",
    tpl: "Template", tpl_blank: "Blank",
    tpl_compare: "Compare product ideas", tpl_compare_d: "Ranks 2-8 ideas by purchase likelihood. Describe what you want to sell in general above, and list your ideas below.",
    tpl_compare_q: "What would keep you from buying something like this?",
    tpl_idea: "New product idea", tpl_idea_d: "Interest, price perception, busiest sales months and channels, plus today's alternatives and what stops people from trying it.",
    tpl_idea_q: "How do you handle this need today?\nWhat would stop you from trying this?",
    tpl_pricing: "Price perception", tpl_pricing_d: "How personas see the price and what they compare it with. It does not recommend a price.",
    tpl_pricing_q: "What would you compare this price with?\nWhat would you expect to be included at this price?",
    tpl_timing: "Campaign timing", tpl_timing_d: "The busiest sales months from official data, and the channels the panel uses.",
    tpl_timing_q: "What kind of offer or moment would make you act right away?",
    tpl_name: "Name or slogan test", tpl_name_d: "Compare 2-5 names or slogans; write your options below, one per line.",
    tpl_name_q: "Which one would be easiest to tell a friend about?",
    chat_open: "Chat with personas", chat_title: "Chat with personas", chat_close: "Close", chat_back: "← Personas", chat_send: "Send", chat_ph: "e.g. Why did you find it expensive?", chat_note: "These are AI personas, not real people; the answers are simulated.", chat_empty: "No personas to chat with in this study.", chat_wb: { yes: "would buy", maybe: "maybe", no: "would not buy" }, chat_cost: (last, total) => `Last reply: $${last.toFixed(4)} · chat total: $${total.toFixed(4)}`, chat_thinking: "Typing…",
  },
};

let lang = localStorage.getItem("am_lang") || (navigator.language || "tr").slice(0, 2);
if (!I18N[lang]) lang = "en";
const t = (k) => I18N[lang][k];
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];

function applyLang() {
  document.documentElement.lang = lang;
  $("#lang").value = lang;
  $$("[data-i18n]").forEach((el) => { const v = t(el.dataset.i18n); if (typeof v === "string") el.textContent = v; });
  $$("[data-ph]").forEach((el) => { el.placeholder = t(el.dataset.ph); });
  templateHint();
  ["#campaign-form", "#site-form"].forEach((s) => customerUI($(s)));
  updateEstimates();
  loadSettings();
}

async function parseResponse(r) {
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || r.statusText), { status: r.status, data });
  return data;
}

function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-AgentMarketing": "1" },
    body: JSON.stringify(body),
  };
  return fetch(path, opts).then(parseResponse);
}

const imageFile = () => $("#campaign-form").elements.image.files[0];

function uploadImage(file) {
  const body = new FormData();
  body.append("file", file);
  return fetch("/api/uploads", { method: "POST", headers: { "X-AgentMarketing": "1" }, body }).then(parseResponse);
}

function showTab(name) {
  $$(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  ["campaign", "site", "reports", "settings"].forEach((n) => $(`#tab-${n}`).classList.toggle("hidden", n !== name));
  if (name === "reports") loadReports();
}

// Study templates: modules to ask, plus starter questions (I18N tpl_<id>_q) that only go into an empty field.
const TEMPLATES = {
  compare: ["ask_ideas"],
  idea: ["ask_price", "ask_timing", "ask_channels"],
  pricing: ["ask_price"],
  timing: ["ask_timing", "ask_channels"],
  name: ["ask_concepts"],
};
const templateHint = () => { const id = $("#template").value; $("#template-hint").textContent = id ? t(`tpl_${id}_d`) : ""; };

function applyTemplate(id) {
  const f = $("#campaign-form");
  const modules = TEMPLATES[id];
  ["ask_ideas", "ask_price", "ask_timing", "ask_concepts", "ask_channels"].forEach((n) => {
    f.elements[n].checked = modules ? modules.includes(n) : f.elements[n].defaultChecked;
  });
  const q = f.elements.custom_questions;
  if (modules && !q.value.trim()) q.value = t(`tpl_${id}_q`);
  templateHint();
  updateEstimates();
}

const lines = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);

// Customer type: its hint, and age and gender filters only for individuals.
function customerUI(f) {
  const type = f.elements.customer_type.value;
  $(".customer-hint", f).textContent = t(`c_hint_${type}`);
  ["age_min", "age_max", "gender"].forEach((n) => { f.elements[n].disabled = type === "businesses"; });
}

// Optional panel filters shared by both forms; empty means "not set".
function panelFilters(f) {
  const n = (name) => (f.elements[name].value === "" ? null : Number(f.elements[name].value));
  return {
    customer_type: f.elements.customer_type.value,
    age_min: n("age_min"), age_max: n("age_max"), gender: f.elements.gender.value,
    cities: f.elements.cities.value.split(",").map((x) => x.trim()).filter(Boolean),
  };
}

function campaignParams() {
  const f = $("#campaign-form");
  const v = (n) => f.elements[n].value;
  const c = (n) => f.elements[n].checked;
  return {
    product_name: v("product_name"), category: v("category"), product_description: v("product_description"),
    audience: v("audience"), country: v("country"), currency: v("currency"),
    personas: Number(v("personas")), language: lang,
    ask_price: c("ask_price"),
    candidate_prices: v("candidate_prices").split(/[,;\s]+/).map(Number).filter((x) => x > 0),
    ask_ideas: c("ask_ideas"), ideas: lines(v("ideas")),
    ask_timing: c("ask_timing"), shop: v("shop"), ask_concepts: c("ask_concepts"), concepts: lines(v("concepts")),
    ask_channels: c("ask_channels"), custom_questions: lines(v("custom_questions")),
    ...panelFilters(f),
  };
}

function siteParams() {
  const f = $("#site-form");
  const v = (n) => f.elements[n].value;
  return { url: v("url"), task: v("task"), audience: v("audience"), personas: Number(v("personas")), max_steps: Number(v("max_steps")), language: lang, ...panelFilters(f) };
}

let estTimer;
function updateEstimates() {
  clearTimeout(estTimer);
  estTimer = setTimeout(() => {
    const p = campaignParams();
    const est = (kind, params, el, extra = {}) => api("/api/estimate", { kind, params, ...extra }).then((e) => { el.textContent = t("est")(e) + (e.provider === "openai" ? t("openai_note") : ""); }).catch(() => { el.textContent = ""; });
    est("campaign", { ...p, product_name: p.product_name || "x", product_description: p.product_description || "x", audience: p.audience || "x", ask_concepts: false, ideas: p.ideas.length > 1 ? p.ideas : ["x", "y"] }, $("#campaign-estimate"), { has_image: !!imageFile() });
    const s = siteParams();
    est("site", { ...s, url: s.url || "https://example.com", task: s.task || "x", audience: s.audience || "x" }, $("#site-estimate"));
  }, 300);
}

async function loadSettings() {
  const s = await api("/api/settings");
  $("#settings-form").elements.provider.value = s.provider;
  $("#key-status").textContent = s.has_key ? t("key_set")(s.key_hint) : t("key_none");
  $("#nokey").classList.toggle("hidden", s.has_key);
}

async function loadReports() {
  const items = await api("/api/reports");
  const box = $("#reports-list");
  box.textContent = "";
  if (!items.length) { box.textContent = t("no_reports"); return; }
  for (const it of items) {
    const row = document.createElement("div");
    row.className = "report-row";
    const a = document.createElement("a");
    a.href = it.url; a.target = "_blank"; a.textContent = it.title;
    const kind = document.createElement("span");
    kind.className = "kind"; kind.textContent = t("kind_" + it.kind);
    const left = document.createElement("div"); left.append(a, kind);
    const right = document.createElement("div");
    right.className = "muted";
    right.textContent = it.date + (it.cost != null ? ` · $${Number(it.cost).toFixed(4)}` : "");
    if (it.kind === "campaign") right.append(" · ", chatButton(it.run));
    row.append(left, right);
    box.append(row);
  }
}

async function startJob(kind, params, budget, button) {
  button.disabled = true;
  const job = $("#job");
  try {
    const { id } = await api("/api/jobs", { kind, params, budget_usd: budget });
    job.classList.remove("hidden");
    $("#job-title").textContent = t("running");
    $("#job-result").textContent = "";
    job.scrollIntoView({ behavior: "smooth" });
    poll(id, button);
  } catch (e) {
    button.disabled = false;
    alertBox(e.message === "busy" ? t("busy") : e.message === "no_key" ? t("no_key_err") : e.message);
  }
}

function alertBox(msg) {
  const job = $("#job");
  job.classList.remove("hidden");
  $("#job-title").textContent = t("failed");
  $("#job-phase").textContent = "";
  $("#job-bar").style.width = "0";
  $("#job-result").innerHTML = "";
  const p = document.createElement("p"); p.className = "error"; p.textContent = msg;
  $("#job-result").append(p);
}

async function poll(id, button) {
  const j = await api(`/api/jobs/${id}`);
  const p = j.progress || {};
  const frac = p.total ? p.done / p.total : 0;
  const order = ["personas", "interviews", "sessions", "debrief", "summary", "done"];
  const idx = Math.max(0, order.indexOf(p.phase));
  $("#job-bar").style.width = `${Math.round(((idx + frac) / order.length) * 100)}%`;
  $("#job-phase").textContent = p.phase ? `${t("phases")[p.phase] || p.phase}${p.total > 1 ? ` (${p.done}/${p.total})` : ""}` : "";
  if (j.status === "running") { setTimeout(() => poll(id, button), 1500); return; }
  button.disabled = false;
  if (j.status === "error") { alertBox(j.error); return; }
  $("#job-title").textContent = t("done");
  $("#job-bar").style.width = "100%";
  const res = $("#job-result");
  res.innerHTML = "";
  if (j.partial) { const w = document.createElement("p"); w.className = "error"; w.textContent = j.partial_kind === "provider" ? `${t("partial_provider")} (${j.partial.slice(0, 300)})` : t("partial"); res.append(w); }
  if (j.answered < j.requested) { const w = document.createElement("p"); w.className = "error"; w.textContent = `${t("shortfall")} ${j.answered} / ${j.requested}`; res.append(w); }
  const info = document.createElement("p");
  const a = document.createElement("a"); a.href = j.report; a.target = "_blank"; a.textContent = t("open_report");
  info.append(a, document.createTextNode(` · ${t("cost")(j.cost || 0)}`));
  if (j.kind === "campaign") info.append(" · ", chatButton(j.report.split("/")[2]));
  const frame = document.createElement("iframe"); frame.className = "report"; frame.src = j.report;
  res.append(info, frame);
}

// ------------------------------------------------------------- persona chat
// History lives here only; the server is stateless and keeps at most 20 messages.

const CHAT_MAX_MESSAGES = 20;
const chat = { run: null, persona: null, messages: [], total: 0 };

function chatButton(run) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "link"; b.textContent = t("chat_open");
  b.addEventListener("click", () => openChat(run));
  return b;
}

async function openChat(run) {
  Object.assign(chat, { run, persona: null, messages: [], total: 0 });
  const section = $("#chat");
  section.classList.remove("hidden");
  $("#chat-box").classList.add("hidden");
  const list = $("#chat-personas");
  list.classList.remove("hidden");
  list.textContent = "";
  section.scrollIntoView({ behavior: "smooth" });
  let personas = [];
  try { personas = await api(`/api/runs/${encodeURIComponent(run)}/personas`); } catch { /* shown as empty */ }
  if (chat.run !== run) return;
  if (!personas.length) { list.textContent = t("chat_empty"); return; }
  for (const p of personas) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "persona-row";
    const name = document.createElement("b"); name.textContent = p.name;
    const info = document.createElement("span"); info.className = "muted";
    info.textContent = [p.age, p.occupation, p.city].filter((x) => x != null && x !== "").join(" · ");
    const wb = document.createElement("span"); wb.className = `wb wb-${p.would_buy}`;
    wb.textContent = t("chat_wb")[p.would_buy] || "–";
    b.append(name, info, wb);
    b.addEventListener("click", () => selectPersona(p));
    list.append(b);
  }
}

function selectPersona(p) {
  Object.assign(chat, { persona: p, messages: [], total: 0 });
  $("#chat-personas").classList.add("hidden");
  $("#chat-box").classList.remove("hidden");
  $("#chat-who").textContent = `${p.name}${p.age ? `, ${p.age}` : ""}${p.occupation ? ` · ${p.occupation}` : ""}`;
  $("#chat-log").textContent = "";
  $("#chat-status").textContent = p.quote ? `“${p.quote}”` : "";
  $("#chat-form").elements.q.focus();
}

function chatLine(role, text) {
  const div = document.createElement("div");
  div.className = `msg msg-${role}`;
  div.textContent = text;
  $("#chat-log").append(div);
  div.scrollIntoView({ block: "nearest" });
}

async function sendChat(e) {
  e.preventDefault();
  const form = e.target;
  const text = form.elements.q.value.trim();
  const button = $("button[type=submit]", form);
  if (!text || !chat.persona || button.disabled) return;
  const { run, persona } = chat;
  button.disabled = true;
  chat.messages.push({ role: "user", content: text });
  chatLine("user", text);
  form.elements.q.value = "";
  $("#chat-status").textContent = t("chat_thinking");
  try {
    // History is user/assistant pairs plus the new question (odd length), so
    // an odd-sized cut of the newest turns still starts with the user.
    const r = await api("/api/chat", { run, persona_id: persona.id, messages: chat.messages.slice(-(CHAT_MAX_MESSAGES - 1)) });
    if (chat.persona !== persona) return;
    chat.messages.push({ role: "assistant", content: r.reply });
    chat.total += r.cost_usd || 0;
    chatLine("assistant", r.reply);
    $("#chat-status").textContent = t("chat_cost")(r.cost_usd || 0, chat.total);
  } catch (err) {
    if (chat.persona !== persona) return;
    chat.messages.pop();  // let the user resend it
    $("#chat-log").lastChild?.remove();
    form.elements.q.value = text;
    $("#chat-status").textContent = err.message === "busy" ? t("busy") : err.message === "no_key" ? t("no_key_err") : err.message;
  } finally {
    button.disabled = false;
  }
}

function initChat() {
  $("#chat-close").addEventListener("click", () => { chat.run = chat.persona = null; $("#chat").classList.add("hidden"); });
  $("#chat-back").addEventListener("click", () => { chat.persona = null; $("#chat-box").classList.add("hidden"); $("#chat-personas").classList.remove("hidden"); });
  $("#chat-form").addEventListener("submit", sendChat);
}

document.addEventListener("DOMContentLoaded", () => {
  initChat();
  $$(".tab").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
  $$("[data-goto]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); showTab(a.dataset.goto); }));
  $("#lang").addEventListener("change", (e) => { lang = e.target.value; localStorage.setItem("am_lang", lang); applyLang(); });
  $("#template").addEventListener("change", (e) => applyTemplate(e.target.value));
  ["#campaign-form", "#site-form"].forEach((s) => {
    const f = $(s);
    f.addEventListener("input", updateEstimates);
    f.addEventListener("change", (e) => { if (e.target.name === "customer_type") customerUI(f); });
  });
  $("#campaign-form").elements.image.addEventListener("change", () => {
    const img = $("#image-preview");
    if (img.src) URL.revokeObjectURL(img.src);
    const file = imageFile();
    img.src = file ? URL.createObjectURL(file) : "";
    img.classList.toggle("hidden", !file);
  });
  $("#campaign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const button = $("button[type=submit]", f);
    const params = campaignParams();
    if (imageFile()) {
      button.disabled = true;
      try {
        params.image = (await uploadImage(imageFile())).id;
      } catch (err) {
        button.disabled = false;
        alertBox(err.message);
        return;
      }
    }
    startJob("campaign", params, Number(f.elements.budget_usd.value), button);
  });
  $("#site-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const f = e.target;
    startJob("site", siteParams(), Number(f.elements.budget_usd.value), $("button[type=submit]", f));
  });
  $("#settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = e.target.elements.api_key;
    const provider = e.target.elements.provider.value;
    try {
      await api("/api/settings", { provider, api_key: input.value });
      input.value = "";
      await loadSettings();
      updateEstimates();
    } catch (err) {
      $("#key-status").textContent = err.message === "busy" ? t("busy") : err.message;
    }
  });
  applyLang();
});
