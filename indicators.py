# -*- coding: utf-8 -*-
"""
indicators.py
--------------
Bir hisse senedi sembolü alır, güncel + geçmiş fiyat verisini çeker,
~37 adet yaygın/köklü teknik analiz göstergesini hesaplar ve her biri
için basit kural tabanlı bir AL / SAT / NÖTR sinyali üretir.

Bu modül YATIRIM TAVSİYESİ vermez; sadece yaygın teknik analiz
kurallarının (Wilder'ın RSI'ı, Appel'in MACD'i, Bollinger bantları,
vb.) mekanik bir uygulamasıdır. Çıktılar bilgilendirme amaçlıdır.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
import yfinance as yf
import pandas_ta_classic as ta


# --------------------------------------------------------------------------
# 1) VERİ ÇEKME
# --------------------------------------------------------------------------

def fetch_data(ticker: str, period: str = "2y", market: str = "auto"):
    """
    ticker: 'THYAO', 'THYAO.IS', 'AAPL' gibi bir sembol.
    market: 'auto' | 'bist' | 'global'
        auto  -> önce girildiği gibi dener, olmazsa '.IS' ekleyip tekrar dener
        bist  -> '.IS' uzantısını zorunlu kılar
        global-> sembolü olduğu gibi kullanır

    Dönüş: (df, resolved_ticker)
    df sütunları: Open, High, Low, Close, Volume (yfinance auto_adjust=True)
    """
    raw = ticker.strip().upper()
    if market == "bist":
        candidates = [raw if raw.endswith(".IS") else raw + ".IS"]
    elif market == "global":
        candidates = [raw]
    else:
        candidates = [raw]
        if not raw.endswith(".IS"):
            candidates.append(raw + ".IS")

    last_err = None
    for cand in candidates:
        try:
            df = yf.Ticker(cand).history(period=period, interval="1d", auto_adjust=True)
            if df is not None and len(df) >= 60:
                df = df.dropna(how="all")
                return df, cand
        except Exception as e:  # noqa: BLE001
            last_err = e
            continue

    raise ValueError(
        f"'{ticker}' için yeterli veri bulunamadı. Sembolü kontrol edin "
        f"(BIST hisseleri için örn. 'THYAO' ya da 'THYAO.IS', global için 'AAPL')."
        + (f" [son hata: {last_err}]" if last_err else "")
    )


# --------------------------------------------------------------------------
# 2) YARDIMCI: sinyal etiketleri
# --------------------------------------------------------------------------
AL, SAT, NOTR = "AL", "SAT", "NÖTR"


def _last(series: pd.Series, default=np.nan):
    try:
        v = series.dropna()
        return float(v.iloc[-1]) if len(v) else default
    except Exception:  # noqa: BLE001
        return default


def _safe(fn, *args, **kwargs):
    """Bir gösterge hesaplaması patlarsa tüm uygulamayı çökertmesin."""
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------
# 3) GÖSTERGE HESAPLAMA + SİNYAL ÜRETİMİ
# --------------------------------------------------------------------------

def compute_signals(df: pd.DataFrame) -> list[dict]:
    """
    df: fetch_data'dan gelen OHLCV dataframe.
    Dönüş: her biri {"kategori","gösterge","değer","sinyal","yorum"} olan liste.
    """
    close, high, low, volume = df["Close"], df["High"], df["Low"], df["Volume"]
    price = _last(close)
    out: list[dict] = []

    def add(kategori, gosterge, deger, sinyal, yorum):
        out.append({
            "kategori": kategori, "gösterge": gosterge,
            "değer": deger, "sinyal": sinyal, "yorum": yorum,
        })

    # ================= TREND (9) =================
    for length in (20, 50, 200):
        sma = _safe(ta.sma, close, length=length)
        if sma is not None:
            v = _last(sma)
            if not np.isnan(v):
                sig = AL if price > v else (SAT if price < v else NOTR)
                add("Trend", f"SMA{length}", f"{v:,.2f}", sig,
                    f"Fiyat SMA{length}'nin {'üzerinde' if sig==AL else 'altında' if sig==SAT else 'üzerinde/altında değil'}")

    ema20 = _safe(ta.ema, close, length=20)
    ema50 = _safe(ta.ema, close, length=50)
    if ema20 is not None and ema50 is not None:
        v20, v50 = _last(ema20), _last(ema50)
        if not np.isnan(v20) and not np.isnan(v50):
            sig = AL if v20 > v50 else (SAT if v20 < v50 else NOTR)
            add("Trend", "EMA20/EMA50 Kesişimi", f"{v20:,.2f} / {v50:,.2f}", sig,
                "Kısa vadeli EMA uzun vadelinin üzerinde (Altın Kesişim eğilimi)" if sig == AL
                else "Kısa vadeli EMA uzun vadelinin altında (Ölüm Kesişimi eğilimi)")

    macd = _safe(ta.macd, close)
    if macd is not None and not macd.empty:
        hist_col = [c for c in macd.columns if c.startswith("MACDh")]
        line_col = [c for c in macd.columns if c.startswith("MACD_")]
        sig_col = [c for c in macd.columns if c.startswith("MACDs")]
        if hist_col and line_col and sig_col:
            h = _last(macd[hist_col[0]])
            l = _last(macd[line_col[0]])
            s = _last(macd[sig_col[0]])
            if not np.isnan(h):
                sig = AL if h > 0 else (SAT if h < 0 else NOTR)
                add("Trend", "MACD", f"çizgi {l:,.3f} / sinyal {s:,.3f}", sig,
                    "MACD çizgisi sinyalin üzerinde (pozitif momentum)" if sig == AL
                    else "MACD çizgisi sinyalin altında (negatif momentum)")

    adx = _safe(ta.adx, high, low, close, length=14)
    if adx is not None and not adx.empty:
        adx_col = [c for c in adx.columns if c.startswith("ADX_")]
        dip_col = [c for c in adx.columns if c.startswith("DMP_")]
        dim_col = [c for c in adx.columns if c.startswith("DMN_")]
        if adx_col:
            v = _last(adx[adx_col[0]])
            dip = _last(adx[dip_col[0]]) if dip_col else np.nan
            dim = _last(adx[dim_col[0]]) if dim_col else np.nan
            if not np.isnan(v):
                if v >= 25 and dip > dim:
                    sig, yorum = AL, f"Güçlü trend (ADX {v:.1f}) ve yön yukarı (+DI > -DI)"
                elif v >= 25 and dim > dip:
                    sig, yorum = SAT, f"Güçlü trend (ADX {v:.1f}) ve yön aşağı (-DI > +DI)"
                else:
                    sig, yorum = NOTR, f"Zayıf/belirsiz trend (ADX {v:.1f} < 25)"
                add("Trend", "ADX (Trend Gücü)", f"{v:.1f}", sig, yorum)

    psar = _safe(ta.psar, high, low, close)
    if psar is not None and not psar.empty:
        l_col = [c for c in psar.columns if c.startswith("PSARl")]
        s_col = [c for c in psar.columns if c.startswith("PSARs")]
        psar_l = _last(psar[l_col[0]]) if l_col else np.nan
        psar_s = _last(psar[s_col[0]]) if s_col else np.nan
        if not np.isnan(psar_l):
            add("Trend", "Parabolic SAR", f"{psar_l:,.2f}", AL, "SAR fiyatın altında (yükseliş desteği)")
        elif not np.isnan(psar_s):
            add("Trend", "Parabolic SAR", f"{psar_s:,.2f}", SAT, "SAR fiyatın üzerinde (düşüş baskısı)")

    aroon = _safe(ta.aroon, high, low, length=14)
    if aroon is not None and not aroon.empty:
        up_col = [c for c in aroon.columns if c.startswith("AROONU")]
        dn_col = [c for c in aroon.columns if c.startswith("AROOND")]
        if up_col and dn_col:
            up, dn = _last(aroon[up_col[0]]), _last(aroon[dn_col[0]])
            if not np.isnan(up):
                sig = AL if up > dn else (SAT if dn > up else NOTR)
                add("Trend", "Aroon", f"Up {up:.0f} / Down {dn:.0f}", sig,
                    "Yükseliş baskın" if sig == AL else "Düşüş baskın" if sig == SAT else "Belirsiz")

    supertrend = _safe(ta.supertrend, high, low, close)
    if supertrend is not None and not supertrend.empty:
        dir_col = [c for c in supertrend.columns if c.startswith("SUPERTd")]
        if dir_col:
            d = _last(supertrend[dir_col[0]])
            if not np.isnan(d):
                sig = AL if d > 0 else SAT
                add("Trend", "Supertrend", "Yükseliş yönü" if sig == AL else "Düşüş yönü", sig,
                    "Supertrend algoritması yükseliş modunda" if sig == AL else "Supertrend algoritması düşüş modunda")

    # ================= MOMENTUM (10) =================
    rsi = _safe(ta.rsi, close, length=14)
    if rsi is not None:
        v = _last(rsi)
        if not np.isnan(v):
            sig = SAT if v >= 70 else (AL if v <= 30 else NOTR)
            add("Momentum", "RSI(14)", f"{v:.1f}", sig,
                "Aşırı alım bölgesi (≥70)" if sig == SAT else "Aşırı satım bölgesi (≤30)" if sig == AL else "Nötr bölge")

    stoch = _safe(ta.stoch, high, low, close)
    if stoch is not None and not stoch.empty:
        k_col = [c for c in stoch.columns if c.startswith("STOCHk")]
        if k_col:
            k = _last(stoch[k_col[0]])
            if not np.isnan(k):
                sig = SAT if k >= 80 else (AL if k <= 20 else NOTR)
                add("Momentum", "Stokastik %K", f"{k:.1f}", sig,
                    "Aşırı alım (≥80)" if sig == SAT else "Aşırı satım (≤20)" if sig == AL else "Nötr bölge")

    stochrsi = _safe(ta.stochrsi, close)
    if stochrsi is not None and not stochrsi.empty:
        k_col = [c for c in stochrsi.columns if c.startswith("STOCHRSIk")]
        if k_col:
            k = _last(stochrsi[k_col[0]])
            if not np.isnan(k):
                sig = SAT if k >= 80 else (AL if k <= 20 else NOTR)
                add("Momentum", "Stokastik RSI", f"{k:.1f}", sig,
                    "Aşırı alım bölgesi" if sig == SAT else "Aşırı satım bölgesi" if sig == AL else "Nötr bölge")

    cci = _safe(ta.cci, high, low, close, length=14)
    if cci is not None:
        v = _last(cci)
        if not np.isnan(v):
            sig = SAT if v >= 100 else (AL if v <= -100 else NOTR)
            add("Momentum", "CCI(14)", f"{v:.1f}", sig,
                "Aşırı alım (≥100)" if sig == SAT else "Aşırı satım (≤-100)" if sig == AL else "Nötr bölge")

    willr = _safe(ta.willr, high, low, close, length=14)
    if willr is not None:
        v = _last(willr)
        if not np.isnan(v):
            sig = SAT if v >= -20 else (AL if v <= -80 else NOTR)
            add("Momentum", "Williams %R", f"{v:.1f}", sig,
                "Aşırı alım (≥-20)" if sig == SAT else "Aşırı satım (≤-80)" if sig == AL else "Nötr bölge")

    roc = _safe(ta.roc, close, length=10)
    if roc is not None:
        v = _last(roc)
        if not np.isnan(v):
            sig = AL if v > 0 else (SAT if v < 0 else NOTR)
            add("Momentum", "ROC(10)", f"{v:.2f}%", sig,
                "Pozitif momentum" if sig == AL else "Negatif momentum" if sig == SAT else "Değişim yok")

    mom = _safe(ta.mom, close, length=10)
    if mom is not None:
        v = _last(mom)
        if not np.isnan(v):
            sig = AL if v > 0 else (SAT if v < 0 else NOTR)
            add("Momentum", "Momentum(10)", f"{v:,.2f}", sig,
                "Fiyat yukarı ivmeleniyor" if sig == AL else "Fiyat aşağı ivmeleniyor" if sig == SAT else "İvme yok")

    trix = _safe(ta.trix, close, length=15)
    if trix is not None and not trix.empty:
        t_col = [c for c in trix.columns if c.startswith("TRIX_")]
        if t_col:
            v = _last(trix[t_col[0]])
            if not np.isnan(v):
                sig = AL if v > 0 else (SAT if v < 0 else NOTR)
                add("Momentum", "TRIX(15)", f"{v:.3f}", sig,
                    "Üçlü düzleştirilmiş momentum pozitif" if sig == AL else "Üçlü düzleştirilmiş momentum negatif")

    uo = _safe(ta.uo, high, low, close)
    if uo is not None:
        v = _last(uo)
        if not np.isnan(v):
            sig = SAT if v >= 70 else (AL if v <= 30 else NOTR)
            add("Momentum", "Ultimate Oscillator", f"{v:.1f}", sig,
                "Aşırı alım bölgesi" if sig == SAT else "Aşırı satım bölgesi" if sig == AL else "Nötr bölge")

    ao = _safe(ta.ao, high, low)
    if ao is not None:
        v = _last(ao)
        if not np.isnan(v):
            sig = AL if v > 0 else (SAT if v < 0 else NOTR)
            add("Momentum", "Awesome Oscillator", f"{v:,.2f}", sig,
                "Pozitif bölge" if sig == AL else "Negatif bölge" if sig == SAT else "Sıfır civarı")

    # ================= VOLATİLİTE (6) =================
    bbands = _safe(ta.bbands, close, length=20, std=2)
    if bbands is not None and not bbands.empty:
        u_col = [c for c in bbands.columns if c.startswith("BBU")]
        l_col = [c for c in bbands.columns if c.startswith("BBL")]
        p_col = [c for c in bbands.columns if c.startswith("BBP")]
        if u_col and l_col:
            u, lo = _last(bbands[u_col[0]]), _last(bbands[l_col[0]])
            if not np.isnan(u):
                sig = SAT if price >= u else (AL if price <= lo else NOTR)
                add("Volatilite", "Bollinger Bantları", f"alt {lo:,.2f} / üst {u:,.2f}", sig,
                    "Fiyat üst banda dayandı (aşırı alım riski)" if sig == SAT
                    else "Fiyat alt banda dayandı (aşırı satım riski)" if sig == AL else "Bant içinde, nötr")
        if p_col:
            bp = _last(bbands[p_col[0]])
            if not np.isnan(bp):
                sig = SAT if bp >= 1 else (AL if bp <= 0 else NOTR)
                add("Volatilite", "Bollinger %B", f"{bp:.2f}", sig,
                    "Üst bandın dışında/üzerinde" if sig == SAT else "Alt bandın dışında/altında" if sig == AL else "Bant aralığında")

    atr = _safe(ta.atr, high, low, close, length=14)
    if atr is not None:
        v = _last(atr)
        if not np.isnan(v):
            pct = v / price * 100 if price else np.nan
            add("Volatilite", "ATR(14)", f"{v:,.2f} ({pct:.1f}% fiyat)", NOTR,
                "Ortalama günlük dalgalanma aralığı — yön bilgisi vermez, risk/stop mesafesi için kullanılır")

    kc = _safe(ta.kc, high, low, close, length=20)
    if kc is not None and not kc.empty:
        u_col = [c for c in kc.columns if c.startswith("KCU")]
        l_col = [c for c in kc.columns if c.startswith("KCL")]
        if u_col and l_col:
            u, lo = _last(kc[u_col[0]]), _last(kc[l_col[0]])
            if not np.isnan(u):
                sig = SAT if price >= u else (AL if price <= lo else NOTR)
                add("Volatilite", "Keltner Kanalları", f"alt {lo:,.2f} / üst {u:,.2f}", sig,
                    "Fiyat üst kanalın üzerinde" if sig == SAT else "Fiyat alt kanalın altında" if sig == AL else "Kanal içinde")

    dc = _safe(ta.donchian, high, low, lower_length=20, upper_length=20)
    if dc is not None and not dc.empty:
        u_col = [c for c in dc.columns if c.startswith("DCU")]
        l_col = [c for c in dc.columns if c.startswith("DCL")]
        if u_col and l_col:
            u, lo = _last(dc[u_col[0]]), _last(dc[l_col[0]])
            if not np.isnan(u):
                sig = AL if price >= u else (SAT if price <= lo else NOTR)
                add("Volatilite", "Donchian Kanalları", f"alt {lo:,.2f} / üst {u:,.2f}", sig,
                    "20 günlük en yüksek seviyede (kırılım)" if sig == AL
                    else "20 günlük en düşük seviyede (kırılım)" if sig == SAT else "Kanal içinde")

    stdev = _safe(ta.stdev, close, length=20)
    if stdev is not None:
        v = _last(stdev)
        if not np.isnan(v):
            pct = v / price * 100 if price else np.nan
            add("Volatilite", "Std. Sapma(20)", f"{v:,.2f} ({pct:.1f}%)", NOTR,
                "Son 20 günün fiyat oynaklığı — yön bilgisi vermez")

    # ================= HACİM (6) =================
    obv = _safe(ta.obv, close, volume)
    if obv is not None and len(obv.dropna()) > 20:
        obv_sma = obv.rolling(20).mean()
        v, s = _last(obv), _last(obv_sma)
        if not np.isnan(v) and not np.isnan(s):
            sig = AL if v > s else (SAT if v < s else NOTR)
            add("Hacim", "OBV (Yığın Hacim)", f"{v:,.0f}", sig,
                "OBV 20 günlük ortalamasının üzerinde (hacim alımı destekliyor)" if sig == AL
                else "OBV 20 günlük ortalamasının altında (hacim satışı destekliyor)")

    mfi = _safe(ta.mfi, high, low, close, volume, length=14)
    if mfi is not None:
        v = _last(mfi)
        if not np.isnan(v):
            sig = SAT if v >= 80 else (AL if v <= 20 else NOTR)
            add("Hacim", "MFI(14)", f"{v:.1f}", sig,
                "Aşırı alım (hacim ağırlıklı)" if sig == SAT else "Aşırı satım (hacim ağırlıklı)" if sig == AL else "Nötr bölge")

    cmf = _safe(ta.cmf, high, low, close, volume, length=20)
    if cmf is not None:
        v = _last(cmf)
        if not np.isnan(v):
            sig = AL if v > 0 else (SAT if v < 0 else NOTR)
            add("Hacim", "Chaikin Para Akışı", f"{v:.3f}", sig,
                "Para girişi pozitif" if sig == AL else "Para çıkışı negatif" if sig == SAT else "Dengeli")

    # Basit 20 günlük hacim-ağırlıklı ortalama fiyat (VWAP yaklaşık)
    typical = (high + low + close) / 3
    vwap20 = (typical * volume).rolling(20).sum() / volume.rolling(20).sum()
    v = _last(vwap20)
    if not np.isnan(v):
        sig = AL if price > v else (SAT if price < v else NOTR)
        add("Hacim", "VWAP (20g yaklaşık)", f"{v:,.2f}", sig,
            "Fiyat hacim ağırlıklı ortalamanın üzerinde" if sig == AL else "Fiyat hacim ağırlıklı ortalamanın altında")

    ad = _safe(ta.ad, high, low, close, volume)
    if ad is not None and len(ad.dropna()) > 20:
        ad_sma = ad.rolling(20).mean()
        v, s = _last(ad), _last(ad_sma)
        if not np.isnan(v) and not np.isnan(s):
            sig = AL if v > s else (SAT if v < s else NOTR)
            add("Hacim", "A/D Line (Toplama/Dağıtım)", f"{v:,.0f}", sig,
                "Toplama baskın (biriktirme)" if sig == AL else "Dağıtım baskın (satış)")

    efi = _safe(ta.efi, close, volume, length=13)
    if efi is not None:
        v = _last(efi)
        if not np.isnan(v):
            sig = AL if v > 0 else (SAT if v < 0 else NOTR)
            add("Hacim", "Force Index(13)", f"{v:,.0f}", sig,
                "Alıcı gücü baskın" if sig == AL else "Satıcı gücü baskın" if sig == SAT else "Dengeli")

    # ================= MUM FORMASYONLARI (son 3 günde tespit) =================
    patterns = ["doji", "engulfing", "hammer", "hangingman",
                "morningstar", "eveningstar", "shootingstar", "3whitesoldiers", "3blackcrows"]
    cdl = _safe(ta.cdl_pattern, df["Open"], high, low, close, name=patterns)
    if cdl is not None and not cdl.empty:
        window = cdl.tail(3)
        bullish_names = {"CDL_HAMMER": "Çekiç", "CDL_MORNINGSTAR": "Sabah Yıldızı",
                         "CDL_3WHITESOLDIERS": "Üç Beyaz Asker"}
        bearish_names = {"CDL_HANGINGMAN": "Asılı Adam", "CDL_EVENINGSTAR": "Akşam Yıldızı",
                         "CDL_SHOOTINGSTAR": "Kayan Yıldız", "CDL_3BLACKCROWS": "Üç Kara Karga"}
        neutral_names = {"CDL_DOJI_10_0.1": "Doji"}
        engulf_col = [c for c in cdl.columns if "ENGULFING" in c.upper()]

        found_bull, found_bear = [], []
        for col in cdl.columns:
            col_upper = col.upper()
            vals = window[col]
            if (vals > 0).any():
                if col_upper in bearish_names:
                    found_bear.append(bearish_names[col_upper])
                elif col_upper not in ("CDL_DOJI",) and "DOJI" not in col_upper:
                    found_bull.append(bullish_names.get(col_upper, col.replace("CDL_", "").title()))
            if (vals < 0).any():
                if col_upper in bullish_names:
                    pass
                else:
                    found_bear.append(bearish_names.get(col_upper, col.replace("CDL_", "").title()))

        if engulf_col:
            ev = window[engulf_col[0]]
            if (ev > 0).any():
                found_bull.append("Yutan Boğa (Bullish Engulfing)")
            if (ev < 0).any():
                found_bear.append("Yutan Ayı (Bearish Engulfing)")

        found_bull, found_bear = list(dict.fromkeys(found_bull)), list(dict.fromkeys(found_bear))
        if found_bull and not found_bear:
            add("Mum Formasyonu", "Tespit Edilen Formasyon(lar)", ", ".join(found_bull), AL,
                "Son 3 günde boğa (yükseliş) formasyonu görüldü")
        elif found_bear and not found_bull:
            add("Mum Formasyonu", "Tespit Edilen Formasyon(lar)", ", ".join(found_bear), SAT,
                "Son 3 günde ayı (düşüş) formasyonu görüldü")
        elif found_bull and found_bear:
            add("Mum Formasyonu", "Tespit Edilen Formasyon(lar)",
                ", ".join(found_bull + found_bear), NOTR, "Karışık sinyaller görüldü")
        else:
            add("Mum Formasyonu", "Tespit Edilen Formasyon(lar)", "Yok", NOTR,
                "Son 3 günde belirgin bir mum formasyonu tespit edilmedi")

    # ================= EK GÖSTERGELER =================

    # Ichimoku Bulutu
    ichi = _safe(ta.ichimoku, high, low, close)
    if ichi is not None:
        ichi_df = ichi[0] if isinstance(ichi, tuple) else ichi
        if ichi_df is not None and not ichi_df.empty:
            a_col = [c for c in ichi_df.columns if c.startswith("ISA")]
            b_col = [c for c in ichi_df.columns if c.startswith("ISB")]
            if a_col and b_col:
                span_a, span_b = _last(ichi_df[a_col[0]]), _last(ichi_df[b_col[0]])
                if not np.isnan(span_a) and not np.isnan(span_b):
                    cloud_top, cloud_bot = max(span_a, span_b), min(span_a, span_b)
                    sig = AL if price > cloud_top else (SAT if price < cloud_bot else NOTR)
                    add("Trend", "Ichimoku Bulutu", f"bulut {cloud_bot:,.2f}-{cloud_top:,.2f}", sig,
                        "Fiyat bulutun üzerinde (yükseliş eğilimi)" if sig == AL
                        else "Fiyat bulutun altında (düşüş eğilimi)" if sig == SAT
                        else "Fiyat bulutun içinde (kararsız bölge)")

    # Fibonacci Geri Çekilme (son 90 günlük salınım)
    if len(df) >= 30:
        lb = df.tail(min(90, len(df)))
        hi_idx, lo_idx = lb["High"].idxmax(), lb["Low"].idxmin()
        swing_high, swing_low = lb["High"].max(), lb["Low"].min()
        diff = swing_high - swing_low
        if diff > 0:
            uptrend = lo_idx < hi_idx
            level_50 = (swing_high - diff * 0.5) if uptrend else (swing_low + diff * 0.5)
            level_618 = (swing_high - diff * 0.618) if uptrend else (swing_low + diff * 0.618)
            sig = AL if price > level_50 else (SAT if price < level_50 else NOTR)
            add("Trend", "Fibonacci Geri Çekilme", f"%50: {level_50:,.2f} / %61.8: {level_618:,.2f}", sig,
                "Fiyat %50 seviyesinin üzerinde tutunuyor" if sig == AL
                else "Fiyat %50 seviyesinin altına sarktı" if sig == SAT else "Tam seviyede")

    # Klasik Pivot Noktası (bir önceki tam güne göre)
    if len(df) >= 2:
        prev = df.iloc[-2]
        p = (prev["High"] + prev["Low"] + prev["Close"]) / 3
        if not np.isnan(p):
            sig = AL if price > p else (SAT if price < p else NOTR)
            add("Trend", "Pivot Noktası (Klasik)", f"P={p:,.2f}", sig,
                "Fiyat pivot seviyesinin üzerinde (alıcılar kontrolde)" if sig == AL
                else "Fiyat pivot seviyesinin altında (satıcılar kontrolde)" if sig == SAT else "Pivot seviyesinde")

    # Yıllıklandırılmış Tarihsel Volatilite (yön belirtmez, bilgi amaçlı)
    log_ret = np.log(close / close.shift(1))
    hv = log_ret.rolling(20).std() * np.sqrt(252) * 100
    v = _last(hv)
    if not np.isnan(v):
        add("Volatilite", "Tarihsel Volatilite (Yıllık.)", f"%{v:.1f}", NOTR,
            "Son 20 günün yıllıklandırılmış oynaklığı — yön bilgisi vermez")

    return out


# --------------------------------------------------------------------------
# 4) ÖZET SKOR
# --------------------------------------------------------------------------

def summarize(signals: list[dict]) -> dict:
    directional = [s for s in signals if s["sinyal"] in (AL, SAT, NOTR)]
    n_al = sum(1 for s in directional if s["sinyal"] == AL)
    n_sat = sum(1 for s in directional if s["sinyal"] == SAT)
    n_notr = sum(1 for s in directional if s["sinyal"] == NOTR)
    total = max(len(directional), 1)
    score = (n_al - n_sat) / total * 100  # -100..+100

    if score >= 40:
        label = "GÜÇLÜ AL"
    elif score >= 15:
        label = "AL"
    elif score <= -40:
        label = "GÜÇLÜ SAT"
    elif score <= -15:
        label = "SAT"
    else:
        label = "NÖTR"

    return {
        "toplam_gösterge": total, "al": n_al, "sat": n_sat, "nötr": n_notr,
        "skor": round(score, 1), "etiket": label,
    }


# --------------------------------------------------------------------------
# 5) POTANSİYEL GİRİŞ / ÇIKIŞ NOKTALARI
# --------------------------------------------------------------------------
#
# ÖNEMLİ: Bunlar "garanti" seviyeler değildir. ATR (volatilite), Donchian
# kanalı (destek/direnç), Fibonacci geri çekilme ve klasik pivot
# seviyelerinin mekanik bir kombinasyonuna dayanır. Amaç, mevcut teknik
# görünümle tutarlı, akla yatkın risk/ödül seviyeleri önermektir —
# kesin alım/satım talimatı değildir.

def compute_entry_exit(df: pd.DataFrame, summary: dict) -> dict | None:
    close, high, low = df["Close"], df["High"], df["Low"]
    price = _last(close)
    if np.isnan(price):
        return None

    atr_s = _safe(ta.atr, high, low, close, length=14)
    atr = _last(atr_s) if atr_s is not None else np.nan
    if np.isnan(atr) or atr <= 0:
        atr = price * 0.02  # veri yetersizse kabaca %2 varsayımsal oynaklık

    dc = _safe(ta.donchian, high, low, lower_length=20, upper_length=20)
    dc_upper = dc_lower = np.nan
    if dc is not None and not dc.empty:
        u_col = [c for c in dc.columns if c.startswith("DCU")]
        l_col = [c for c in dc.columns if c.startswith("DCL")]
        if u_col:
            dc_upper = _last(dc[u_col[0]])
        if l_col:
            dc_lower = _last(dc[l_col[0]])

    # Pivot (bir önceki tam güne göre)
    piv_p = piv_r1 = piv_s1 = np.nan
    if len(df) >= 2:
        prev = df.iloc[-2]
        piv_p = (prev["High"] + prev["Low"] + prev["Close"]) / 3
        piv_r1 = 2 * piv_p - prev["Low"]
        piv_s1 = 2 * piv_p - prev["High"]

    # Fibonacci (son 90 günlük salınım, %50 seviyesi)
    fib_50 = np.nan
    if len(df) >= 30:
        lb = df.tail(min(90, len(df)))
        swing_high, swing_low = lb["High"].max(), lb["Low"].min()
        diff = swing_high - swing_low
        if diff > 0:
            uptrend = lb["Low"].idxmin() < lb["High"].idxmax()
            fib_50 = (swing_high - diff * 0.5) if uptrend else (swing_low + diff * 0.5)

    bias = summary.get("etiket", "NÖTR")
    result = {"fiyat": price, "atr": atr, "bias": bias}

    def _below(*vals):
        cands = [v for v in vals if not np.isnan(v) and v < price]
        return max(cands) if cands else None

    def _above(*vals):
        cands = [v for v in vals if not np.isnan(v) and v > price]
        return min(cands) if cands else None

    if bias in ("AL", "GÜÇLÜ AL"):
        support = _below(dc_lower, fib_50, piv_s1, price - 1.5 * atr)
        resistance = _above(dc_upper, piv_r1, price + 3 * atr)
        entry_low = support if support is not None else price - 1 * atr
        entry_high = price
        stop = min(entry_low - 0.5 * atr, price - 2 * atr)
        target = resistance if resistance is not None else price + 2 * atr
        risk = price - stop
        reward = target - price
        rr = (reward / risk) if risk > 0 else np.nan
        result.update({
            "yön": "LONG (alış pozisyonu için)",
            "giriş_bölgesi": (round(entry_low, 2), round(entry_high, 2)),
            "hedef_1": round(target, 2),
            "hedef_2": round(price + (target - price) * 1.6, 2),
            "stop_loss": round(stop, 2),
            "risk_odul": round(rr, 2) if not np.isnan(rr) else None,
            "not": ("Genel görünüm yükseliş yönlü. Doğrudan piyasa fiyatından girmek yerine "
                    "belirtilen destek bölgesine çekilme beklemek riski azaltabilir."),
        })
    elif bias in ("SAT", "GÜÇLÜ SAT"):
        resistance = _above(dc_upper, fib_50, piv_r1, price + 1.5 * atr)
        support = _below(dc_lower, piv_s1, price - 3 * atr)
        entry_low = price
        entry_high = resistance if resistance is not None else price + 1 * atr
        stop = max(entry_high + 0.5 * atr, price + 2 * atr)
        target = support if support is not None else price - 2 * atr
        risk = stop - price
        reward = price - target
        rr = (reward / risk) if risk > 0 else np.nan
        result.update({
            "yön": "SHORT (açığa satış için — BIST'te kaldıraçlı/VİOP enstrümanı gerektirir)",
            "giriş_bölgesi": (round(entry_low, 2), round(entry_high, 2)),
            "hedef_1": round(target, 2),
            "hedef_2": round(price - (price - target) * 1.6, 2),
            "stop_loss": round(stop, 2),
            "risk_odul": round(rr, 2) if not np.isnan(rr) else None,
            "not": ("Genel görünüm düşüş yönlü. Sadece spot alım yapılabiliyorsa bu bölüm "
                    "yeni alım için beklemeyi, mevcut pozisyon varsa temkinli olmayı işaret eder."),
        })
    else:
        result.update({
            "yön": "NÖTR — net yön yok",
            "giriş_bölgesi": None,
            "hedef_1": round(resistance, 2) if (resistance := _above(dc_upper, piv_r1)) else None,
            "hedef_2": None,
            "stop_loss": round(support, 2) if (support := _below(dc_lower, piv_s1)) else None,
            "risk_odul": None,
            "not": ("Sinyaller karışık/nötr. Yeni pozisyon için direncin üzerinde kapanış (yükseliş "
                    "teyidi) ya da desteğin altında kapanış (düşüş teyidi) beklemek daha temkinli olur."),
        })

    return result


# --------------------------------------------------------------------------
# 6) ANALİST GÖRÜŞLERİ (yalnızca Yahoo Finance'in kapsadığı hisseler için)
# --------------------------------------------------------------------------

def fetch_analyst_data(resolved_ticker: str) -> dict:
    """
    Dönüş: {
        "fiyat_hedefi": {"current","low","high","mean","median"} ya da None,
        "analist_sayısı": int ya da None,
        "konsensus": "GÜÇLÜ AL"/"AL"/"NÖTR"/"SAT"/"GÜÇLÜ SAT" ya da None,
        "trend_tablosu": DataFrame ya da None (dönem bazlı AL/SAT dağılımı),
        "son_degisiklikler": DataFrame ya da None (kurum, eski/yeni not, tarih),
        "veri_var_mi": bool
    }
    Not: BIST hisselerinin çoğu için Yahoo Finance'te uluslararası analist
    kapsamı bulunmaz — bu durumda veri_var_mi=False döner.
    """
    out = {
        "fiyat_hedefi": None, "analist_sayısı": None, "konsensus": None,
        "trend_tablosu": None, "son_degisiklikler": None, "veri_var_mi": False,
    }
    try:
        t = yf.Ticker(resolved_ticker)
    except Exception:  # noqa: BLE001
        return out

    pt = _safe(lambda: t.analyst_price_targets)
    if pt is not None and isinstance(pt, dict) and pt.get("mean"):
        out["fiyat_hedefi"] = pt
        out["veri_var_mi"] = True

    info = _safe(lambda: t.info) or {}
    out["analist_sayısı"] = info.get("numberOfAnalystOpinions")

    rec = _safe(lambda: t.recommendations)
    if rec is not None and not rec.empty:
        out["trend_tablosu"] = rec
        out["veri_var_mi"] = True
        row0 = rec.iloc[0]
        weights = {"strongBuy": 2, "buy": 1, "hold": 0, "sell": -1, "strongSell": -2}
        total_n = sum(row0.get(k, 0) for k in weights)
        if total_n > 0:
            wscore = sum(row0.get(k, 0) * w for k, w in weights.items()) / total_n
            if wscore >= 1.2:
                out["konsensus"] = "GÜÇLÜ AL"
            elif wscore >= 0.4:
                out["konsensus"] = "AL"
            elif wscore <= -1.2:
                out["konsensus"] = "GÜÇLÜ SAT"
            elif wscore <= -0.4:
                out["konsensus"] = "SAT"
            else:
                out["konsensus"] = "NÖTR"

    ud = _safe(lambda: t.upgrades_downgrades)
    if ud is not None and not ud.empty:
        ud_sorted = ud.sort_index(ascending=False).head(15).reset_index()
        out["son_degisiklikler"] = ud_sorted
        out["veri_var_mi"] = True

    return out
