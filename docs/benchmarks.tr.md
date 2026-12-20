# Test sonuçları

Aralık 2026, Claude Haiku 5.5 personaları. Personalar gerçek sonuçları hiç görmedi.

## Resmi anketle karşılaştırma

1.000 Türkiye personasına Eurostat anketinden beş soru sorduk (16–74 yaş):

| Şunu yapanların oranı | Panel | Resmi | Fark (puan) |
|---|---|---|---|
| üretken yapay zekâ (3 ay) | %34,7 | %34,3 | +0,4 |
| internet bankacılığı (3 ay) | %68,0 | %69,2 | −1,2 |
| internetten alışveriş (12 ay) | %59,9 | %56,0 | +3,9 |
| internetten satış (3 ay) | %15,3 | %10,5 | +4,8 |
| sosyal medya (3 ay) | %72,9 | %82,8 | −9,9 |

Yaş ve cinsiyet gruplarında hata daha büyük: dört ülkede (Türkiye, Almanya, Fransa, İtalya) ortalama 9–11 puan. Panel özellikle 65 yaş üstü Türklerin internet kullanımını abartıyor. Grup rakamlarını kesin değer değil, yön olarak oku.

Kendin çalıştır: `uv run python -m benchmarks.eurostat --mode probability --n-tr 200 --n 100` (API anahtarını kullanır, yaklaşık 0,23 $).

## TinyTroupe ile karşılaştırma

Aynı model, aynı 244 persona, aynı beş soru, dört ülke:

| | AgentMarketing | [TinyTroupe](https://github.com/microsoft/TinyTroupe) 0.9.0 |
|---|---|---|
| Ortalama hata (düşük olan iyi) | **8,5 puan** | 15,0 puan |
| 1.000 persona maliyeti | **yaklaşık 0,44 $** | yaklaşık 4,30 $ |

- AgentMarketing olasılık, TinyTroupe evet/hayır sordu. Farkın çoğu bundan geliyor: AgentMarketing de evet/hayır sorunca hatası 13,7 puan.
- TinyTroupe Claude'u resmi olarak desteklemiyor; kendi adaptörümüzle, prompt önbelleği olmadan çalıştı. Bu, doğruluğunu düşürmüş ve maliyetini artırmış olabilir.

## Satın alma testi

| Soru | Neyle karşılaştırdık | Sonuç |
|---|---|---|
| Hangi ürün daha çok alınır? | 2.058 Amerikalı, 40 market ürünü ([Twin-2K-500](https://huggingface.co/datasets/LLM-Digital-Twin/Twin-2K-500)) | Sıra korelasyonu 0,74 |
| Kaç kişi alır? | aynı | Panel %38, gerçek %43 |

## Tekrarlanabilirlik

Aynı kahve aboneliği kampanyasını, her seferinde yeni oluşturulan 100 personayla 5 kez çalıştırdık:

| | 5 testin sonucu |
|---|---|
| Beklenen alıcı oranı (ortalama satın alma olasılığı) | %12,6–13,6 |
| En çok tercih edilen mesaj | 5 testte de aynı (%49–60) |
| En çok seçilen iki kanal | 5 testte de aynı (arkadaş ve aile, Instagram) |
| "Evet, alırım" oranı | %5–14, daha oynak |

Sonuçların birbirine yakın çıkması panelin tutarlı olduğunu gösterir, doğru olduğunu değil.

## Sınırlar

- Satın alma cevapları insanların söyledikleri, gerçek satış değil; ürünler tanınmış ABD ürünleri.
- Yeni ürünler, Türk ürünleri ve gerçek kampanya satışları henüz test edilmedi.
- Fiyat belirlemek ya da kazanan başlığı tahmin etmek için kullanma; panel bu testlerde başarılı olmadı.
- Repoda şimdilik yalnızca Eurostat testinin kodu var.
