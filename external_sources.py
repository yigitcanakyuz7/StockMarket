# -*- coding: utf-8 -*-
"""
external_sources.py
--------------------
Yahoo Finance'e ek olarak:
  1) Finnhub'dan (ücretsiz API anahtarıyla) global hisseler için ikinci
     bir bağımsız analist tavsiye trendi kaynağı,
  2) Hem BIST hem global hisseler için, o hisseye özel "hızlı erişim"
     linkleri (Fintables, TradingView, Yahoo Finance, TipRanks,
     StockAnalysis) — bu linkler VERİ ÇEKMEZ, sadece ilgili sitenin
     kendi sayfasına yönlendirir. Böylece kullanıcı tek tıkla birden
     fazla kaynağı kendisi kontrol edebilir.

Dürüstlük notu: Bloomberg, Fintables, TipRanks gibi platformların
büyük çoğunluğu ücretli/kapalı API'lere sahiptir ya da hiç API
sunmaz. Bu dosya onları "kazımaya" (scraping) çalışmaz — bu hem
kırılgan hem de çoğu sitenin kullanım şartlarına aykırı olur.
"""

from __future__ import annotations
import requests

FINNHUB_BASE = "https://finnhub.io/api/v1"


def fetch_finnhub_recommendations(api_key: str, ticker: str) -> dict:
    """
    Finnhub'ın ücretsiz katmanındaki 'recommendation trends' uç noktasını
    çağırır (global hisseler için; BIST hisselerinde veri olmayabilir).

    Dönüş: {"veri_var_mi": bool, "trend_tablosu": list[dict] | None, "hata": str | None}
    """
    if not api_key or not api_key.strip():
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": "API anahtarı girilmedi."}

    try:
        resp = requests.get(
            f"{FINNHUB_BASE}/stock/recommendation",
            params={"symbol": ticker, "token": api_key.strip()},
            timeout=10,
        )
    except requests.RequestException as e:
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": f"Bağlantı hatası: {e}"}

    if resp.status_code == 401:
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": "Finnhub API anahtarı geçersiz."}
    if resp.status_code == 403:
        return {"veri_var_mi": False, "trend_tablosu": None,
                "hata": "Bu veri Finnhub'ın ücretsiz planında sunulmuyor (premium gerektiriyor)."}
    if resp.status_code == 429:
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": "Finnhub istek limiti aşıldı, birazdan tekrar deneyin."}
    if resp.status_code != 200:
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": f"Finnhub hata kodu: {resp.status_code}"}

    try:
        data = resp.json()
    except ValueError:
        return {"veri_var_mi": False, "trend_tablosu": None, "hata": "Finnhub'dan beklenmeyen yanıt formatı."}

    if not data:
        return {"veri_var_mi": False, "trend_tablosu": None,
                "hata": "Bu hisse için Finnhub'da analist verisi bulunamadı (BIST hisselerinde sık görülür)."}

    return {"veri_var_mi": True, "trend_tablosu": data, "hata": None}


def build_quick_links(base_ticker: str, market: str) -> list[dict]:
    """
    base_ticker: '.IS' uzantısı OLMADAN sembol (örn. 'THYAO', 'AAPL')
    market: 'bist' ya da 'global'

    Dönüş: [{"etiket": str, "url": str}, ...]
    Not: Bunlar sadece dış bağlantılardır, veri çekmez.
    """
    t = base_ticker.strip().upper()
    tl = t.lower()
    links = []

    if market == "bist":
        links.append({"etiket": "📊 Fintables — Analist Tavsiyeleri", "url": f"https://fintables.com/sirketler/{t}/analist-tavsiyeleri"})
        links.append({"etiket": "📈 TradingView — BIST Fikirleri", "url": f"https://www.tradingview.com/symbols/BIST-{t}/ideas/"})
        links.append({"etiket": "🟣 Yahoo Finance — Analiz", "url": f"https://finance.yahoo.com/quote/{t}.IS/analysis"})
    else:
        links.append({"etiket": "🟣 Yahoo Finance — Analiz", "url": f"https://finance.yahoo.com/quote/{t}/analysis"})
        links.append({"etiket": "🎯 TipRanks — Fiyat Hedefi", "url": f"https://www.tipranks.com/stocks/{tl}/forecast"})
        links.append({"etiket": "📉 StockAnalysis — Tahmin", "url": f"https://stockanalysis.com/stocks/{tl}/forecast/"})
        links.append({"etiket": "📈 TradingView — Fikirler", "url": f"https://www.tradingview.com/symbols/{t}/ideas/"})

    return links
