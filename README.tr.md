# AgentMarketing

**Fikrini, kampanyanı ya da siteni gerçek müşterilere para harcamadan önce yapay zekâ müşteri paneliyle test et.**

[English](README.md)

AgentMarketing, kendi bilgisayarında çalışan ücretsiz ve açık kaynak bir uygulama. Ne çıkarmak istediğini ve kimin için olduğunu anlatırsın; her birinin kendi yaşı, geliri, alışkanlıkları ve tutumu olan yapay zekâ personalarından oluşan bir panel ne düşündüğünü söyler. Sonunda Türkçe ya da İngilizce bir rapor alırsın.

- **Kampanya ve fikir testi.** Hangi fiyat aralığı kabul edilebilir? Hangi ayda çıkmak mantıklı? Hangi slogan ya da teklif daha iyi çalışır? Hedef kitlene hangi kanallardan ulaşılır? İnsanları satın almaktan ne alıkoyuyor? Kendi sorularını da ekleyebilirsin.
- **Site ve tanıtım sayfası testi.** Personalar sayfanı gerçek bir tarayıcıda açar ve bir görevi yapmaya çalışır (kayıt olmak, satın almak, fiyatı bulmak). Kimin başardığını, nerede takıldıklarını ve neyin kafalarını karıştırdığını görürsün.

> **Sonuçları ilk eleme olarak oku, kesin gerçek olarak değil.** Cevaplar gerçek müşterilerden değil, yapay zekâ personalarından gelir. Simüle paneller genellikle gerçek insanlardan daha olumlu ve daha az çeşitli cevap verir. AgentMarketing'i zayıf fikirleri erken ve ucuza elemek ve gerçek müşterilerle neyi test edeceğine karar vermek için kullan.

## Nasıl görünüyor

Ürünü ve hedef kitleyi anlat, soruları seç, başlamadan önce tahmini maliyeti gör:

![Kahve aboneliği için doldurulmuş kampanya testi formu](docs/app-tr.png)

Rapor tarayıcında açılır:

![Örnek raporun ilk bölümü: satın alma ilgisi, fiyat duyarlılığı grafiği ve üç fiyatta satın alma niyeti](docs/report-tr.png)

**[Örnek raporun tamamını aç (PDF)](docs/sample-report-tr.pdf)**: uydurma bir kahve aboneliği, 20 persona, 0,07 $. (Aralık 2026 testi, yazılı özet olmadan.)

> **Bu örnekteki fiyatlar nasıl okunmalı:** Panel yalnızca 20 kişilik. Van Westendorp optimal fiyatı (374 TL) insanların fiyatı nasıl algıladığını ölçer, satın alma niyetini değil. Bu yüzden 349 TL'de satın alma niyeti %0 çıkabilir. İki sonucu birlikte okuyun.

## Benzerleriyle karşılaştırma

| | Barındırılan sentetik araştırma araçları | AgentMarketing |
|---|---|---|
| Fiyat | Ücretli paketler; örneğin [PersonaHive Starter](https://personahive.ai/pricing) 79 $/ay, [Synthetic Users](https://www.syntheticusers.com/pricing) 12.500 $/yıldan başlıyor (19 Aralık 2026'da bakıldı) | Ücretsiz; API kullanımını ödersin |
| Veri nerede | Sağlayıcının sunucularında | Senin bilgisayarında; prompt’lar seçili API sağlayıcısına gider |
| Dil | Çoğunlukla İngilizce | Türkçe ve İngilizce |
| Kaynak kodu | Kapalı | Açık (MIT) |

## Başlarken

[uv](https://docs.astral.sh/uv/getting-started/installation/) ve bir Anthropic veya OpenAI API anahtarı gerekiyor.

```bash
git clone https://github.com/Bahadirbalci0/AgentMarketing.git
cd AgentMarketing
uv run agentmarketing
```

Uygulama tarayıcında `http://127.0.0.1:8765` adresinde açılır. **Ayarlar**’a git, **Anthropic (Claude)** veya **OpenAI** sağlayıcısını seç, ilgili API anahtarını yapıştır ve kaydet.

**Claude API anahtarı almak için:** [platform.claude.com](https://platform.claude.com) adresinde hesap aç, küçük bir kredi yükle ve *API Keys* bölümünden bir anahtar oluştur. Claude Pro ya da Max aboneliği API erişimi içermez; API ayrı ve kullanıma göre ücretlendirilir.

**Site testi için** tarayıcıyı bir kez kur:

```bash
uv run playwright install chromium
```

İlk çalıştırmada bilgisayarda çalışan küçük bir embedding modeli de (yaklaşık 220 MB) indirilir.

## Maliyet

Model çağrıları için Anthropic'e ödeme yaparsın; AgentMarketing'in kendisi ücretsiz. Uygulama her testten önce tahmini maliyeti gösterir, belirlediğin harcama limitinde durur ve gerçek maliyeti her raporda yazar.

| Test | Tahmini maliyet |
|---|---|
| Kampanya testi, 40 persona | yaklaşık 0,04–0,15 $ |
| Kampanya testi, 200 persona | yaklaşık 0,09–0,35 $ |
| Site testi, 3 persona × 15 adım | yaklaşık 0,65–3,30 $ |

Bunlar varsayılan Claude modelleriyle token sayılarından yapılmış tahminler, henüz çok sayıda gerçek çalıştırmayla ölçülmedi. OpenAI ile rutin çağrılar yaklaşık 10 kat pahalıdır (Claude Haiku 5.5 yerine GPT-6.1 Terra); uygulama tahmini seçili sağlayıcıya göre hesaplar. Her testin gerçek maliyeti raporunda ve `usage.json` dosyasında yazar. Kullanılan modelin fiyatı bilinmiyorsa, harcama limiti olan bir test o çağrıyı bedava saymak yerine durur.

Kendi testlerimizin gerçek maliyeti (Claude Haiku 5.5, kampanya özeti için ayrıca Sonnet 5.5; Aralık 2026):

| Test | Persona | Maliyet |
|---|---|---|
| Kampanya testi: fiyat, üç mesaj ve bir ek soru | 20 | 0,07 $ |
| Anket karşılaştırması, Türkiye, beş soru | 500 | 0,25 $ |
| Anket karşılaştırması, dört ülke, beş soru | 1.400 | 0,61 $ |

## Kampanya raporunda neler var

- Satın alma ilgisi ve evet / belki / hayır dağılımı, genel ve benimseme segmentine göre (yenilikçilerden geride kalanlara)
- Van Westendorp fiyat duyarlılığı: kabul edilebilir fiyat aralığı, optimal fiyat ve kayıtsızlık noktası
- Aday fiyatlarında satın alma niyeti ve gelir endeksi
- Ürünü çıkarmak ya da kampanya yapmak için en uygun aylar
- Konsept / mesaj karşılaştırması (her personaya farklı sırayla gösterilir)
- Kanallar, satın almama sebepleri, ikna edecek şeyler, personalardan sözler, kendi sorularına cevaplar
- İsteğe bağlı görsel testi: reklam, ambalaj, logo ya da afiş yükle; ne kadar beğenildiğini ve nedenini gör
- Bu rakamlardan yazılmış kısa bir özet ve öneriler
- Raporu paylaşmak için "PDF olarak kaydet" butonu

Panel gerçekçi bir benimseme segmenti karışımıyla kurulur (çoğu insan erken benimseyen değildir). Bu, yapay zekâ personalarının fazla hevesli olma eğilimini dengeler. Türkiye'deki testlerde her personanın yaşı, cinsiyeti ve ili, belirlediğin ya da hedef kitlede yazdığın aralıkta ("25-40 yaş arası, İstanbul'da yaşayan anneler") resmi nüfus verisinden (TÜİK; yaş ve cinsiyet için Eurostat üzerinden) çekilir. Rapor panelin nasıl kurulduğunu yazar; ülke nüfus payları bir varsayımdır, müşterilerinin dağılımı değildir.

İşletmelere satıyorsan "Müşterilerin kim?" sorusunda *İşletmeler*i (ya da *İkisi de*: örneğin gönderenleri firma, alıcıları birey olan bir lojistik sitesi; panel yarı yarıya bölünür) seç. İşletme personaları firmalardaki karar vericilerdir: Türkiye için sektör ve büyüklük girişim sayılarından (Eurostat iş demografisi, TÜİK derlemesi), il nüfus payından, personanın rolü (sahip, satın alma, günlük kullanıcı) firma büyüklüğüne göre çekilir. Sektörü daraltmak için hedef kitlede yaz ("e-ticaret satıcıları, üreticiler"). Türkiye dışında modele yalnızca büyüklük ve rol ipuçları verilir.

Şablonlar (yeni ürün fikri, fiyat belirleme, kampanya zamanlaması, isim veya slogan testi) doğru soruları hazır seçer. Testten sonra istediğin personayla sohbet edip ek sorular sorabilirsin.

## Ne kadar doğru?

Türkiye için 1.000 personaya, Eurostat'ın resmi internet kullanımı anketinden beş soru sorduk; anket rakamlarını göstermedik:

| Şunu yapanların oranı | Panel | Resmi |
|---|---|---|
| internetten alışveriş (12 ay) | %59,9 | %56,0 |
| internet bankacılığı (3 ay) | %68,0 | %69,2 |
| sosyal medya (3 ay) | %72,9 | %82,8 |
| internetten satış (3 ay) | %15,3 | %10,5 |
| üretken yapay zekâ (3 ay) | %34,7 | %34,3 |

Ülke genelinde çoğu sonuç yakın (sosyal medya 10 puan düşük); yaş ve cinsiyet grupları daha az güvenilir. Gerçek satış tahmini henüz test edilmedi. [Tüm sonuçlar ve yöntem](docs/benchmarks.tr.md).

### TinyTroupe ile karşılaştırma

Dört ülkeden aynı 244 persona, aynı beş soru, aynı model (Claude Haiku 5.5). Ortalama hata (puan), düşük olan iyi:

| | Türkiye | Almanya | Fransa | İtalya | Ortalama |
|---|---|---|---|---|---|
| AgentMarketing, olasılık sorunca (uygulamanın yöntemi) | 8,1 | 8,3 | 9,1 | 8,5 | **8,5** |
| AgentMarketing, evet/hayır sorunca | 8,7 | 15,2 | 14,8 | 16,1 | 13,7 |
| [TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0, evet/hayır sorunca | 10,5 | 18,7 | 18,0 | 12,8 | 15,0 |

Kazanç çoğunlukla sorma biçiminden geliyor. İki araç da evet/hayır sorunca fark kesin konuşmak için çok küçük. TinyTroupe kendi Claude adaptörümüzle, prompt önbelleği olmadan çalıştı. Bu bizim kendi testimiz. [Yöntem, maliyet ve sınırlar](docs/benchmarks.tr.md#tinytroupe-ile-karşılaştırma).

## Sorumlu kullanım

Site testini sadece sana ait ya da test etme iznin olan sayfalarda çalıştır. Simüle cevapları gerçek müşteri araştırması gibi sunma.

## Lisans

[MIT](LICENSE). Site testi motoru [UXAgent](https://github.com/neuhai/UXAgent) üzerine kurulmuştur (Lu et al., 2025, [arXiv:2504.09407](https://arxiv.org/abs/2504.09407)).
