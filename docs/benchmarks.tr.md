# Ölçümlerin ayrıntıları

## Ne kadar doğru?

Paneli, personaların hiç görmediği resmi anket sonuçlarıyla karşılaştırıyoruz. `benchmarks/eurostat.py` paneli bir testteki gibi kurar ve her personaya Eurostat hanehalkı bilişim anketinden beş soru sorar (16–74 yaş, 2026). Personalara hiçbir anket rakamı verilmez, sadece kim oldukları anlatılır. Aşağıdaki sonuçlar olasılıkla cevap (persona bir ihtimal söyler, kod evet/hayır çeker), Claude Haiku 5.5, iki ölçüm (seed 7 ve 11), Türkiye için 200, diğer ülkeler için 100'er personayla alındı; bir ölçüm yaklaşık 0,23 $ tutar.

| Şunu yapanların oranı | Türkiye panel | Türkiye resmi | Almanya panel | Almanya resmi |
|---|---|---|---|---|
| internetten alışveriş (12 ay) | %58–61 | %56,0 | %69–71 | %81,5 |
| internet bankacılığı (3 ay) | %69–70 | %69,2 | %74–79 | %73,9 |
| sosyal medya (3 ay) | %75–76 | %82,8 | %49–61 | %62,7 |
| internetten satış (3 ay) | %13–16 | %10,5 | %17–18 | %27,8 |
| üretken yapay zekâ (3 ay) | %34–36 | %34,3 | %31–33 | %41,9 |

Türkiye için daha büyük bir ölçüm (19 Aralık 2026, 1.000 persona: seed 23 ve 29, 500'er kişi):

| Şunu yapanların oranı | Panel | Resmi | Fark (puan) |
|---|---|---|---|
| internetten alışveriş (12 ay) | %59,9 | %56,0 | +3,9 |
| internet bankacılığı (3 ay) | %68,0 | %69,2 | −1,2 |
| sosyal medya (3 ay) | %72,9 | %82,8 | −9,9 |
| internetten satış (3 ay) | %15,3 | %10,5 | +4,8 |
| üretken yapay zekâ (3 ay) | %34,7 | %34,3 | +0,4 |

Persona sayısını artırmak gruplar arasındaki hataları düzeltmedi; yani bunlar şans değil, panelin yanlılığı. İnternetten alışveriş 25–34 yaşta düşük (%83'e karşı %75), 65–74 yaşta yüksek (%10'a karşı %24) çıkıyor. İnternet bankacılığında kadın-erkek farkı da olduğundan küçük (resmi: erkek %82, kadın %56; panel: %71 ve %65).

Bu sorular genel davranışlarla ilgili. Satın almaya daha yakın sorular [aşağıda](#satın-alma-fiyat-ay-ve-başlık). Panelin gerçek bir kampanyanın satışını tahmin edip edemediği **henüz test edilmedi**.

Küçük ölçümlerden öğrendiklerimiz:

- Tüm gruplarda (cinsiyet, yaş) ve dört ülkede (Türkiye, Almanya, Fransa, İtalya) ortalama mutlak hata yaklaşık 9–11 puan; buna hiç ayar yapmadığımız dört soru da dahil.
- Ülke genelinde Türkiye ve İtalya yakın; Almanya ve Fransa birkaç soruda düşük çıkıyor.
- Zayıf nokta yaş grupları: panel 65–74 yaş Türklerin internet kullanımını abartıyor (%9,6'ya karşı %22–28), yaşlı Alman ve Fransızlarınkini ise düşük gösteriyor. Alt grup rakamlarını kesin değer olarak değil, yön olarak oku.
- Doğrudan evet/hayır yerine ihtimal sormak, ayar yapılmayan sorulardaki hatayı 13,5'ten 9,5 puana indirdi ve cinsiyet farkının yönünü düzeltti. Personalara kodla eğitim, yerleşim ve çalışma durumu eklemek sonuçları kötüleştirdi (her ülke daha düşük çıktı), bu yüzden kullanılmıyor.

Kendin çalıştır: `uv run python -m benchmarks.eurostat --mode probability --n-tr 200 --n 100` (API anahtarını kullanır).

### TinyTroupe ile karşılaştırma

[TinyTroupe](https://github.com/microsoft/TinyTroupe), Microsoft'un dil modelleriyle insanları simüle eden açık kaynak kütüphanesi. 19 Aralık 2026'da AgentMarketing'in oluşturduğu 300 personaya (Türkiye 150; Almanya, Fransa ve İtalya 50'şer) aynı beş anket sorusunu iki araçla da, aynı modelle (Claude Haiku 5.5) sorduk. TinyTroupe bunların 244'ünden kullanılabilir cevap verdi; aşağıdaki hatalar bu 244 persona için. Düşük olan daha iyi.

| Ortalama hata (puan) | Türkiye | Almanya | Fransa | İtalya | Ortalama |
|---|---|---|---|---|---|
| AgentMarketing, olasılık sorunca (uygulamanın yöntemi) | 8,1 | 8,3 | 9,1 | 8,5 | **8,5** |
| AgentMarketing, evet/hayır sorunca | 8,7 | 15,2 | 14,8 | 16,1 | 13,7 |
| TinyTroupe 0.9.0, evet/hayır sorunca | 10,5 | 18,7 | 18,0 | 12,8 | 15,0 |

| Maliyet | Persona | Toplam | Persona başına |
|---|---|---|---|
| AgentMarketing, personaları oluşturmak dahil | 1.400 | 0,61 $ | yaklaşık 0,0004 $ |
| TinyTroupe, personalar hazır verildi | 300 | 1,30 $ | yaklaşık 0,0043 $ |

Bu sonuçlar nasıl okunmalı:

- **Kazanç daha iyi bir motordan değil, büyük ölçüde sorma biçiminden geliyor.** İki araç da evet/hayır sorunca aradaki fark (13,7'ye karşı 15,0) kesin konuşmak için çok küçük. Hatayı düşüren şey olasılık sormak.
- TinyTroupe'a da olasılık sorduk, ama API kredimiz bitmeden yalnızca Türkiye tamamlandı. Cevap verdiği 113 personada (150 içinden) hatası 15,2 puan, AgentMarketing'in 9,7 puan.
- TinyTroupe Claude'u resmi olarak desteklemiyor. Kendi yazdığımız bir adaptörle bağladık; bu, bazı cevapları ve doğruluğu düşürmüş olabilir. Adaptör prompt önbelleği de kullanmadı, yani TinyTroupe muhtemelen buradakinden ucuza çalıştırılabilir.
- TinyTroupe düşünen, davranan ve birbiriyle konuşan insanları simüle ediyor; bu yüzden daha çok ve daha uzun çağrı yapıyor (burada persona başına yaklaşık 35.000 girdi token'ı). Bu anketin ölçmediği şeyleri yapabiliyor.
- Bu bizim kendi testimiz ve internet kullanımıyla ilgili beş soruya dayanıyor. Satış tahmini hakkında bir şey söylemiyor.
- Bu karşılaştırmanın kodu ve ham sonuçları henüz repoda değil; yani şimdilik başkaları testi tekrarlayamaz.

## Satın alma, fiyat, ay ve başlık

Aralık 2026, Claude Haiku 5.5 personaları. Geçme sınırlarını gerçek cevaplara bakmadan önce belirledik.

| Soru | Neyle karşılaştırdık | Sonuç |
|---|---|---|
| Hangi ürünü daha çok kişi alır? | 2.058 Amerikalı, rastgele fiyatlarla 40 market ürünü ([Twin-2K-500](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500)) | Sıra korelasyonu 0,74 (%95 aralığı 0,53–0,87). Ucuz ürünü öne koymak 0,62 veriyor |
| Kaç kişi alır? | aynı | %43'e karşı %38; ürün başına ortalama 9 puan hata. Her ürüne aynı ortalamayı söylemek 10,8 veriyor |
| Hangi fiyat? | aynı | Başarısız, aşağıda |
| İnsanlar neden internetten almaz? | [Eurostat 2021](https://doi.org/10.2908/ISOC_EC_INB21), Türkiye, 8 neden | Sıra korelasyonu 0,64, tam geçme sınırında; ortalama 11 puan hata. Fransa 0,67, Almanya 0,36 |
| En çok hangi ay satılır? | [Eurostat aylık satışları](https://doi.org/10.2908/STS_TRTU_M), Türkiye, 8 mağaza türü | 8 türün 5'inde panelin ilk sıradaki ayı resmi ilk üçe girdi. Hep eylül demek 6 veriyor |
| Hangi başlık daha çok tıklanır? | 100 [Upworthy](https://upworthy.natematias.com/) A/B testi | 100'de 51, şans düzeyi. Personasız, doğrudan Claude Sonnet 5.5'e sorunca 70 |
| Hangi başlık daha çok oy alır? | Aynı görselli 150 Reddit paylaşım çifti | 150'de 73, şans düzeyi. Doğrudan Claude Sonnet %57; %59'luk geçme sınırının altında |

**Fiyat.** Uygulamanın aday fiyat sorusunda alacağını söyleyenler:

| Fiyat, normal fiyatın yüzdesi | 20 | 60 | 100 | 140 | 180 |
|---|---|---|---|---|---|
| İnsanlar | %70 | %55 | %40 | %27 | %20 |
| Panel | %44 | %35 | %6 | %1 | %0 |

Panelin en iyi bulduğu fiyatı seçmek olası gelirin %33'ünü, normal fiyatta kalmak %10'unu kaybettirirdi. Rapor bu yüzden artık fiyat önermiyor.

Sınırlar: satın alma cevapları insanların söyledikleri, gerçek alışveriş değil; ürünler de tanınmış ABD ürünleri. Yeni ürünler, Türk ürünleri ve sloganlar için böyle bir testimiz yok. Bu testlerin kodu ve ham sonuçları henüz repoda değil.
