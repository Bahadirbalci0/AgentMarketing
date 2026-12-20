# AgentMarketing

**Fikrini, kampanyanı ya da siteni gerçek müşterilere para harcamadan önce yapay zekâ müşteri paneliyle test et.**

[English](README.md)

AgentMarketing, kendi bilgisayarında çalışan ücretsiz ve açık kaynak bir uygulama. Ne çıkarmak istediğini ve kimin için olduğunu anlatırsın; her birinin kendi yaşı, geliri, alışkanlıkları ve tutumu olan yapay zekâ personalarından oluşan bir panel ne düşündüğünü söyler. Sonunda Türkçe ya da İngilizce bir rapor alırsın.

- **Kampanya ve fikir testi.** Ürün fikirlerinden hangisi daha çok alıcı bulur? İnsanları satın almaktan ne alıkoyuyor? Hedef kitlene hangi kanallardan ulaşılır? Mesajların hakkında ne düşünüyorlar? Kendi sorularını da ekleyebilirsin.
- **Site ve tanıtım sayfası testi.** Personalar sayfanı gerçek bir tarayıcıda açar ve bir görevi yapmaya çalışır (kayıt olmak, satın almak, fiyatı bulmak). Kimin başardığını, nerede takıldıklarını ve neyin kafalarını karıştırdığını görürsün.

> **Sonuçları ilk eleme olarak oku, kesin gerçek olarak değil.** Cevaplar gerçek müşterilerden değil, yapay zekâ personalarından gelir. Simüle paneller genellikle gerçek insanlardan daha olumlu ve daha az çeşitli cevap verir. AgentMarketing'i zayıf fikirleri erken ve ucuza elemek ve gerçek müşterilerle neyi test edeceğine karar vermek için kullan.

## Nasıl görünüyor

Ürünü ve hedef kitleyi anlat, soruları seç, başlamadan önce tahmini maliyeti gör:

![Kahve aboneliği için doldurulmuş kampanya testi formu](docs/app-tr.png)

Rapor tarayıcında açılır:

![Örnek rapordan bir bölüm: satın alma olasılığına göre sıralanmış dört ürün fikri ve personaların fiyatı nasıl gördüğü](docs/report-tr.png)

**[Örnek raporun tamamını aç (PDF)](docs/sample-report-tr.pdf)**: uydurma bir kahve aboneliği, 20 persona, 0,07 $. (Aralık 2026 testi.)

## Benzerleriyle karşılaştırma

| | Bulutta çalışan sentetik araştırma araçları | AgentMarketing |
|---|---|---|
| Fiyat | Ücretli paketler; örneğin [PersonaHive Starter](https://personahive.ai/pricing) 79 $/ay, [Synthetic Users](https://www.syntheticusers.com/pricing) 12.500 $/yıldan başlıyor (19 Aralık 2026'da bakıldı) | Ücretsiz; API kullanımını ödersin |
| Veri nerede | Sağlayıcının sunucularında | Senin bilgisayarında; prompt'lar seçili API sağlayıcısına gider |
| Dil | Çoğunlukla İngilizce | Türkçe ve İngilizce |
| Kaynak kodu | Kapalı | Açık (MIT) |

## Başlarken

[uv](https://docs.astral.sh/uv/getting-started/installation/) ve bir Anthropic veya OpenAI API anahtarı gerekiyor.

```bash
git clone https://github.com/Bahadirbalci0/AgentMarketing.git
cd AgentMarketing
uv run agentmarketing
```

Uygulama tarayıcında `http://127.0.0.1:8765` adresinde açılır. **Ayarlar**'a git, **Anthropic (Claude)** veya **OpenAI** sağlayıcısını seç, ilgili API anahtarını yapıştır ve kaydet.

**Claude API anahtarı almak için:** [platform.claude.com](https://platform.claude.com) adresinde hesap aç, küçük bir kredi yükle ve *API Keys* bölümünden bir anahtar oluştur. Claude Pro ya da Max aboneliği API erişimi içermez; API ayrı ve kullanıma göre ücretlendirilir.

**Site testi için** tarayıcıyı bir kez kur:

```bash
uv run playwright install chromium
```

İlk site testinde, bilgisayarında çalışan küçük bir embedding modeli de (yaklaşık 220 MB) indirilir.

## Maliyet

Model çağrıları için API sağlayıcına ödeme yaparsın; AgentMarketing'in kendisi ücretsiz. Uygulama her testten önce tahmini maliyeti gösterir, belirlediğin harcama limitinde durur ve gerçek maliyeti her raporda yazar.

| Test | Tahmini maliyet |
|---|---|
| Kampanya testi, 40 persona | yaklaşık 0,04–0,15 $ |
| Kampanya testi, 200 persona | yaklaşık 0,09–0,35 $ |
| Site testi, 3 persona × 15 adım | yaklaşık 0,65–3,30 $ |

Bunlar varsayılan Claude modelleriyle token sayılarından yapılmış tahminler, henüz çok sayıda gerçek çalıştırmayla ölçülmedi. OpenAI ile rutin çağrılar yaklaşık 10 kat pahalıdır (Claude Haiku 5.5 yerine GPT-6.1 Terra); uygulama tahmini seçili sağlayıcıya göre hesaplar. Her testin gerçek maliyeti raporunda ve `usage.json` dosyasında yazar. Kullanılan modelin fiyatı bilinmiyorsa, harcama limiti olan bir test o çağrıyı bedava saymak yerine durur.

Kendi testlerimizin gerçek maliyeti (Claude Haiku 5.5, kampanya özeti için ayrıca Sonnet 5.5; Aralık 2026):

| Test | Persona | Maliyet |
|---|---|---|
| Kampanya testi: dört fikir, fiyat, üç mesaj ve bir ek soru | 20 | 0,07 $ |
| Anket karşılaştırması, Türkiye, beş soru | 500 | 0,25 $ |
| Anket karşılaştırması, dört ülke, beş soru | 1.400 | 0,61 $ |

## Kampanya raporunda neler var

- Satın alma ilgisi ve evet / belki / hayır dağılımı, genel ve benimseme segmentine göre (yenilikçilerden geride kalanlara)
- Ürün fikri karşılaştırması: 2–8 fikir, satın alma olasılığına göre sıralı
- Personaların fiyatı nasıl gördüğü (Van Westendorp ve aday fiyatların); fiyat önerisi değildir
- Mağaza türüne göre satışların yoğun olduğu aylar, resmi Eurostat verisinden (yalnızca Türkiye)
- Konsept / mesaj karşılaştırması: panelin tercihi, kazanan tahmini değil
- Kanallar, satın almama sebepleri, ikna edecek şeyler, personalardan sözler, kendi sorularına cevaplar
- İsteğe bağlı görsel testi: reklam, ambalaj, logo ya da afiş yükle; ne kadar beğenildiğini ve nedenini gör
- Bu rakamlardan yazılmış kısa bir özet ve öneriler
- Raporu paylaşmak için "PDF olarak kaydet" butonu

Panel gerçekçi bir benimseme segmenti karışımıyla kurulur (çoğu insan erken benimseyen değildir). Bu, yapay zekâ personalarının fazla hevesli olma eğilimini dengeler. Türkiye'deki testlerde her personanın yaşı, cinsiyeti ve ili, belirlediğin ya da hedef kitlede yazdığın aralıkta ("25-40 yaş arası, İstanbul'da yaşayan anneler") resmi nüfus verisinden (TÜİK; yaş ve cinsiyet için Eurostat üzerinden) çekilir. Rapor panelin nasıl kurulduğunu yazar; ülke nüfus payları bir varsayımdır, müşterilerinin dağılımı değildir.

İşletmelere satıyorsan "Müşterilerin kim?" sorusunda *İşletmeler* seçeneğini işaretle. Müşterilerin hem firma hem bireyse *İkisi de* seçeneğini kullan (örneğin gönderenleri firma, alıcıları birey olan bir lojistik sitesi); panel yarı yarıya bölünür. İşletme personaları firmalardaki karar vericilerdir: Türkiye için sektör ve büyüklük girişim sayılarından (Eurostat iş demografisi, TÜİK derlemesi), il nüfus payından, personanın rolü (sahip, satın alma, günlük kullanıcı) firma büyüklüğüne göre çekilir. Sektörü daraltmak için hedef kitlede yaz ("e-ticaret satıcıları, üreticiler"). Türkiye dışında modele yalnızca büyüklük ve rol ipuçları verilir.

Şablonlar (yeni ürün fikri, fikir karşılaştırma, fiyat algısı, kampanya zamanlaması, isim veya slogan testi) doğru soruları hazır seçer. Testten sonra istediğin personayla sohbet edip ek sorular sorabilirsin.

## Ne kadar doğru?

**Türkiye'yi iyi tanıyor.** 1.000 personaya resmi Eurostat anketinden beş soru sorduk, rakamları göstermedik. Beş sonucun dördü resmi sonuca 5 puandan yakın çıktı:

| Şunu yapanların oranı | Panel | Resmi | Kaynak |
|---|---|---|---|
| üretken yapay zekâ (3 ay) | %34,7 | %34,3 | [Eurostat](https://doi.org/10.2908/ISOC_AI_IAIU) |
| internet bankacılığı (3 ay) | %68,0 | %69,2 | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |
| internetten alışveriş (12 ay) | %59,9 | %56,0 | [Eurostat](https://doi.org/10.2908/ISOC_EC_IB20) |
| internetten satış (3 ay) | %15,3 | %10,5 | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |
| sosyal medya (3 ay) | %72,9 | %82,8 | [Eurostat](https://doi.org/10.2908/ISOC_CI_AC_I) |

**Hangi ürünün daha çok alınacağını iyi sıralıyor.** 40 market ürününde panelin sıralaması, ABD'de 2.058 gerçek kişiyle yapılan araştırmadaki "alırım" cevaplarına yakın çıktı (sıra korelasyonu 0,74). Kaynak: Twin-2K-500 [verisi](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500) ve [makalesi](https://arxiv.org/abs/2505.17479).

**Tekrarlayınca benzer sonuç veriyor.** Aynı kampanyayı yeni personalarla 5 kez çalıştırdık; beklenen alıcı oranı hep %12,6–13,6 arasında çıktı.

### Microsoft TinyTroupe'tan daha ucuz ve daha isabetli

Anket testimizde, aynı model ve aynı personalarla:

| | AgentMarketing | [Microsoft TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0 |
|---|---|---|
| Ortalama hata (düşük olan iyi) | **8,5 puan** | 15,0 puan |
| 1.000 persona maliyeti | **yaklaşık 0,44 $** | yaklaşık 4,30 $ |

Dört ülkenin dördünde de hatamız daha düşük çıktı. <sub>Kendi testimiz: 244 persona, internet kullanımıyla ilgili beş soru. AgentMarketing olasılık, TinyTroupe evet/hayır sordu; farkın çoğu bundan geliyor. TinyTroupe kendi adaptörümüzle, prompt önbelleği olmadan çalıştı.</sub>

[Test sonuçları ve sınırlar](docs/benchmarks.tr.md)

## Kaynaklar ve makaleler

Testlerde ve uygulamada kullandıklarımız:

- [Eurostat](https://ec.europa.eu/eurostat): internet kullanımı anketleri ve [aylık perakende satışları](https://doi.org/10.2908/STS_TRTU_M)
- Toubia vd., 2025, [Twin-2K-500](https://arxiv.org/abs/2505.17479): 2.058 Amerikalının cevapları
- Matias vd., 2021, [The Upworthy Research Archive](https://doi.org/10.1038/s41597-021-00934-7): gerçek başlık testleri
- Salem vd., 2025, [TinyTroupe](https://arxiv.org/abs/2507.09788): Microsoft'un persona simülasyonu
- Lu vd., 2025, [UXAgent](https://arxiv.org/abs/2504.09407): site testi motorunun temeli

Aynı konuda okunabilecek araştırmalar:

- Maier vd., 2025, [LLMs Reproduce Human Purchase Intent](https://arxiv.org/abs/2510.08338)
- Brand, Israeli ve Ngwe, 2023, [Using LLMs for Market Research](https://doi.org/10.2139/ssrn.4395751)

## Sorumlu kullanım

Site testini sadece sana ait ya da test etme iznin olan sayfalarda çalıştır. Simüle cevapları gerçek müşteri araştırması gibi sunma.

## Lisans

[MIT](LICENSE). Site testi motoru [UXAgent](https://github.com/neuhai/UXAgent) üzerine kurulmuştur (Lu et al., 2025, [arXiv:2504.09407](https://arxiv.org/abs/2504.09407)).
