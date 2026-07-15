# Teknik Analiz Paneli

Bir hisse kodu girip 36 adet yaygın/köklü teknik göstergenin, potansiyel
giriş/çıkış seviyelerinin, uluslararası analist görüşlerinin ve isteğe
bağlı bir AI özetinin bir arada göründüğü, hem BIST hem global hisselerle
çalışan bir Streamlit paneli.

## ⚠️ Önemli not
Bu araç **yatırım tavsiyesi vermez**. Yaygın teknik analiz kurallarının
mekanik bir uygulamasıdır; teknik analizin öngörü gücü akademik
literatürde tartışmalıdır. Kararlarını tek bu araca dayandırma.

## Kurulum

Python 3.10+ önerilir.

```bash
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## Çalıştırma

```bash
streamlit run app.py
```

Tarayıcıda otomatik açılmazsa terminalde çıkan `Local URL` adresine
(genelde `http://localhost:8501`) gidin.

## Sekmeler

### 📊 Teknik Analiz
- Mum grafiği (SMA20/50, Bollinger Bantları ile)
- **Potansiyel giriş/çıkış seviyeleri:** ATR, Donchian kanalı, Fibonacci
  ve pivot seviyelerinin bileşiminden hesaplanan giriş bölgesi, 2 hedef
  seviyesi, stop-loss ve risk/ödül oranı. Genel teknik skor AL/SAT/NÖTR
  olmasına göre yön ve seviyeler otomatik uyarlanır. **Bunlar kesin
  seviyeler değil, mekanik bir risk yönetimi başlangıç noktasıdır.**
- "🔍 Tüm göstergelerin detayını göster" anahtarıyla 36 göstergenin tek
  tek değeri/sinyali/yorumu.

### 🧑‍💼 Analist Görüşleri
Yahoo Finance üzerinden o hisseyi kapsayan uluslararası analistlerin:
- Konsensüs notu (Güçlü Al / Al / Nötr / Sat / Güçlü Sat)
- Ortalama/düşük/yüksek fiyat hedefleri
- Zaman içinde tavsiye dağılımı
- Son not değişiklikleri (kurum, eski/yeni not, tarih)

**Not:** BIST hisselerinin çoğu için bu veri **bulunmaz** — uluslararası
aracı kurumlar genelde Türk hisselerini kapsam dışında tutar. Bu durumda
sekme "veri bulunamadı" bilgisini gösterir; bu bir hata değildir.

**Ek: Finnhub (ikinci kaynak) + Hızlı Erişim Linkleri**
- **Finnhub:** Yahoo'dan bağımsız, ücretsiz ikinci bir global analist
  tavsiye trendi kaynağı. finnhub.io'dan ücretsiz bir API anahtarı
  alıp panelde girerek kullanabilirsiniz. Esas olarak global hisselerde
  veri döner.
- **Hızlı Erişim Linkleri:** Fintables, TradingView, Yahoo Finance,
  TipRanks, StockAnalysis gibi sitelerin **o anki hisseye özel**
  sayfalarını tek tıkla yeni sekmede açan bağlantılar. Bu linkler veri
  çekmez — sadece doğru sayfaya yönlendirir; karşılaştırmayı siz
  yaparsınız.
- **Neden "tüm siteleri otomatik çekmiyoruz":** Çoğu analist platformu
  (Bloomberg, TipRanks, Fintables vb.) kapalı/ücretli API kullanır ya
  da hiç API sunmaz. Bunları kazımak (scraping) hem kırılgan hem de
  çoğu sitenin kullanım şartlarına aykırı olur — bu yüzden bunun
  yerine gerçek bir API (Finnhub) + yönlendirme linkleri tercih edildi.

### 🤖 AI'ya Sor
Panelde zaten hesaplanmış olan tüm veriyi (göstergeler, seviyeler,
analist verisi) bağlam olarak Anthropic'in Claude modeline gönderip
doğal dilde bir özet/yorum ister.

- **Kendi Anthropic API anahtarınızı** girmeniz gerekir —
  https://console.anthropic.com üzerinden alınır, kullanım başına
  ücretlendirilir. Anahtar yalnızca o oturumda tutulur, diske
  **yazılmaz**.
- Bu bir "borsa kehanet motoru" değildir: model sadece panelde
  gördüğünüz veriyi okuyup yorumluyor, kendi başına canlı piyasa
  bilgisine sahip değil ve geleceği tahmin etmiyor. Hiçbir yapay zeka
  modelinin "en güvenilir borsa tahmincisi" olduğuna dair bilimsel bir
  konsensüs yoktur.

## Kullanım

1. Üstteki kutuya hisse kodunu yazın:
   - **BIST hisseleri:** `THYAO`, `ASELS`, `GARAN` gibi — "Otomatik" mod
     `.IS` uzantısını kendisi dener.
   - **Global hisseler:** `AAPL`, `MSFT`, `NVDA` gibi.
2. Zaman aralığını seçip **Analiz Et**'e basın.
3. Üstteki üç sekme arasında gezinin.

## Veri kaynağı ve gecikme

Fiyat/hacim ve analist verileri Yahoo Finance üzerinden `yfinance` ile
çekilir. BIST verileri serbest kaynaklarda genelde ~15 dakika
gecikmelidir.

## Gösterge listesi (36)

**Trend (12):** SMA20/50/200, EMA20/50 kesişimi, MACD, ADX, Parabolic
SAR, Aroon, Supertrend, Ichimoku Bulutu, Fibonacci Geri Çekilme, Klasik
Pivot Noktası

**Momentum (10):** RSI, Stokastik, Stokastik RSI, CCI, Williams %R,
ROC, Momentum, TRIX, Ultimate Oscillator, Awesome Oscillator

**Volatilite (7):** Bollinger Bantları, Bollinger %B, ATR, Keltner
Kanalları, Donchian Kanalları, Std. Sapma, Tarihsel Volatilite

**Hacim (6):** OBV, MFI, Chaikin Para Akışı, VWAP (20g yaklaşık),
A/D Line, Force Index

**Mum Formasyonu (1 birleşik gösterge):** Doji, Yutan Boğa/Ayı, Çekiç,
Asılı Adam, Sabah/Akşam Yıldızı, Kayan Yıldız, Üç Beyaz Asker/Kara Karga

## Dosya yapısı

- `app.py` — Streamlit arayüzü (3 sekme)
- `indicators.py` — veri çekme, gösterge/seviye hesaplama, analist verisi
- `ai_advisor.py` — Claude API entegrasyonu (bağlam oluşturma + sorgu)
- `external_sources.py` — Finnhub (ikinci kaynak) + hızlı erişim linkleri
- `requirements.txt` — bağımlılıklar
