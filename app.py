# -*- coding: utf-8 -*-
"""
Teknik Analiz Paneli
---------------------
Çalıştırmak için:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import pandas_ta_classic as ta

from indicators import (
    fetch_data, compute_signals, summarize, compute_entry_exit,
    fetch_analyst_data, AL, SAT, NOTR,
)
from ai_advisor import build_context, ask_ai
from external_sources import fetch_finnhub_recommendations, build_quick_links

st.set_page_config(page_title="Teknik Analiz Paneli", page_icon="📊", layout="wide")

# --------------------------------------------------------------------------
# STİL
# --------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');
html, body, [class*="css"]  { font-family: 'Inter', sans-serif; }

.big-price { font-size: 2.4rem; font-weight: 800; margin-bottom: 0; }
.sub-info  { color: #8a8f98; font-size: 0.95rem; margin-top: -6px; }

.badge {
    display: inline-block; padding: 10px 22px; border-radius: 999px;
    font-weight: 800; font-size: 1.25rem; letter-spacing: 0.03em;
}
.badge-strongbuy  { background: #0f5132; color: #d1f7dd; }
.badge-buy        { background: #1c7c4f22; color: #16a34a; border: 2px solid #16a34a; }
.badge-neutral    { background: #33363d22; color: #9ca3af; border: 2px solid #6b7280; }
.badge-sell       { background: #dc262622; color: #ef4444; border: 2px solid #ef4444; }
.badge-strongsell { background: #7f1d1d; color: #ffd6d6; }

.metric-card {
    background: rgba(127,127,127,0.06); border: 1px solid rgba(127,127,127,0.15);
    border-radius: 14px; padding: 14px 18px; text-align: center;
}
.metric-num { font-size: 1.6rem; font-weight: 800; }
.metric-lbl { font-size: 0.8rem; color: #8a8f98; text-transform: uppercase; letter-spacing: 0.05em; }

.sig-AL   { color: #16a34a; font-weight: 700; }
.sig-SAT  { color: #ef4444; font-weight: 700; }
.sig-NÖTR { color: #9ca3af; font-weight: 700; }

.level-card {
    background: rgba(127,127,127,0.06); border: 1px solid rgba(127,127,127,0.15);
    border-radius: 14px; padding: 16px 20px; margin-top: 6px;
}
.level-row { display: flex; justify-content: space-between; padding: 4px 0; font-size: 0.95rem; }
.level-lbl { color: #8a8f98; }
.level-val { font-weight: 700; }

.ai-bubble {
    background: rgba(99,102,241,0.08); border: 1px solid rgba(99,102,241,0.25);
    border-radius: 14px; padding: 16px 20px; margin-top: 10px; line-height: 1.55;
}

.disclaimer {
    font-size: 0.78rem; color: #8a8f98; border-top: 1px solid rgba(127,127,127,0.2);
    padding-top: 14px; margin-top: 28px;
}
</style>
""", unsafe_allow_html=True)

BADGE_CLASS = {
    "GÜÇLÜ AL": "badge-strongbuy", "AL": "badge-buy", "NÖTR": "badge-neutral",
    "SAT": "badge-sell", "GÜÇLÜ SAT": "badge-strongsell",
}
CONSENSUS_COLOR = {
    "GÜÇLÜ AL": "#0f5132", "AL": "#16a34a", "NÖTR": "#9ca3af",
    "SAT": "#ef4444", "GÜÇLÜ SAT": "#7f1d1d",
}

# --------------------------------------------------------------------------
# ÜST BAR — girdi
# --------------------------------------------------------------------------
st.title("📊 Teknik Analiz Paneli")
st.caption("Bir hisse kodu girin — 36 teknik gösterge, giriş/çıkış seviyeleri, analist görüşleri ve "
           "AI özet yorumu otomatik hazırlanır. Yalnızca bilgilendirme amaçlıdır, yatırım tavsiyesi değildir.")

c1, c2, c3, c4 = st.columns([2, 1.2, 1, 1])
with c1:
    ticker_input = st.text_input("Hisse kodu", value="THYAO", placeholder="örn. THYAO, ASELS, AAPL, MSFT")
with c2:
    market = st.selectbox("Piyasa", ["Otomatik", "BIST", "Global"], index=0)
with c3:
    period = st.selectbox("Zaman aralığı", ["6mo", "1y", "2y", "5y"], index=2)
with c4:
    st.write("")
    st.write("")
    go_btn = st.button("🔎 Analiz Et", type="primary", use_container_width=True)

market_map = {"Otomatik": "auto", "BIST": "bist", "Global": "global"}


@st.cache_data(ttl=300, show_spinner=False)
def _load(ticker, mkt, per):
    return fetch_data(ticker, period=per, market=mkt)


@st.cache_data(ttl=900, show_spinner=False)
def _load_analyst(resolved_ticker):
    return fetch_analyst_data(resolved_ticker)


if go_btn or "df" in st.session_state:
    if go_btn:
        try:
            with st.spinner("Veri çekiliyor ve göstergeler hesaplanıyor..."):
                df, resolved = _load(ticker_input, market_map[market], period)
                signals = compute_signals(df)
                summary = summarize(signals)
                entry_exit = compute_entry_exit(df, summary)
                analyst = _load_analyst(resolved)
            st.session_state["df"] = df
            st.session_state["resolved"] = resolved
            st.session_state["signals"] = signals
            st.session_state["summary"] = summary
            st.session_state["entry_exit"] = entry_exit
            st.session_state["analyst"] = analyst
            st.session_state["ai_answer"] = None
        except Exception as e:  # noqa: BLE001
            st.error(f"⚠️ {e}")
            st.stop()

    df = st.session_state["df"]
    resolved = st.session_state["resolved"]
    signals = st.session_state["signals"]
    summary = st.session_state["summary"]
    entry_exit = st.session_state["entry_exit"]
    analyst = st.session_state["analyst"]

    price = df["Close"].iloc[-1]
    prev = df["Close"].iloc[-2]
    chg = (price / prev - 1) * 100

    st.divider()

    # ---------------- ÜST BİLGİ (her sekmede ortak) ----------------
    top_l, top_r = st.columns([1.3, 1])
    with top_l:
        st.markdown(f"<div class='big-price'>{resolved} &nbsp; {price:,.2f}</div>", unsafe_allow_html=True)
        arrow = "▲" if chg >= 0 else "▼"
        color = "#16a34a" if chg >= 0 else "#ef4444"
        st.markdown(
            f"<div class='sub-info'><span style='color:{color}'>{arrow} {chg:+.2f}%</span> &nbsp;·&nbsp; "
            f"son {len(df)} işlem günü &nbsp;·&nbsp; veri: Yahoo Finance</div>",
            unsafe_allow_html=True,
        )
        st.write("")
        badge_cls = BADGE_CLASS.get(summary["etiket"], "badge-neutral")
        st.markdown(f"<span class='badge {badge_cls}'>{summary['etiket']}</span>", unsafe_allow_html=True)

    with top_r:
        m1, m2, m3 = st.columns(3)
        with m1:
            st.markdown(f"<div class='metric-card'><div class='metric-num' style='color:#16a34a'>{summary['al']}</div><div class='metric-lbl'>AL sinyali</div></div>", unsafe_allow_html=True)
        with m2:
            st.markdown(f"<div class='metric-card'><div class='metric-num' style='color:#9ca3af'>{summary['nötr']}</div><div class='metric-lbl'>Nötr</div></div>", unsafe_allow_html=True)
        with m3:
            st.markdown(f"<div class='metric-card'><div class='metric-num' style='color:#ef4444'>{summary['sat']}</div><div class='metric-lbl'>SAT sinyali</div></div>", unsafe_allow_html=True)

    st.write("")

    tab_teknik, tab_analist, tab_ai = st.tabs(["📊 Teknik Analiz", "🧑‍💼 Analist Görüşleri", "🤖 AI'ya Sor"])

    # ======================================================================
    # SEKME 1 — TEKNİK ANALİZ
    # ======================================================================
    with tab_teknik:
        sma20 = ta.sma(df["Close"], length=20)
        sma50 = ta.sma(df["Close"], length=50)
        bb = ta.bbands(df["Close"], length=20, std=2)
        bb_u = [c for c in bb.columns if c.startswith("BBU")][0] if bb is not None else None
        bb_l = [c for c in bb.columns if c.startswith("BBL")][0] if bb is not None else None

        plot_df = df.tail(180)
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=plot_df.index, open=plot_df["Open"], high=plot_df["High"],
            low=plot_df["Low"], close=plot_df["Close"], name="Fiyat",
            increasing_line_color="#16a34a", decreasing_line_color="#ef4444",
        ))
        fig.add_trace(go.Scatter(x=plot_df.index, y=sma20.reindex(plot_df.index), name="SMA20",
                                  line=dict(color="#f59e0b", width=1.4)))
        fig.add_trace(go.Scatter(x=plot_df.index, y=sma50.reindex(plot_df.index), name="SMA50",
                                  line=dict(color="#3b82f6", width=1.4)))
        if bb_u and bb_l:
            fig.add_trace(go.Scatter(x=plot_df.index, y=bb[bb_u].reindex(plot_df.index), name="Bollinger Üst",
                                      line=dict(color="rgba(150,150,150,0.4)", width=1, dash="dot")))
            fig.add_trace(go.Scatter(x=plot_df.index, y=bb[bb_l].reindex(plot_df.index), name="Bollinger Alt",
                                      line=dict(color="rgba(150,150,150,0.4)", width=1, dash="dot"),
                                      fill="tonexty", fillcolor="rgba(150,150,150,0.06)"))
        fig.update_layout(
            height=420, margin=dict(l=10, r=10, t=10, b=10),
            xaxis_rangeslider_visible=False, template="plotly_dark",
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)

        # ---------------- POTANSİYEL GİRİŞ / ÇIKIŞ NOKTALARI ----------------
        st.subheader("🎯 Potansiyel Giriş / Çıkış Seviyeleri")
        st.caption("ATR, Donchian kanalı, Fibonacci ve pivot seviyelerinin mekanik bir bileşimidir — "
                   "kesin seviyeler değildir, risk yönetimi için bir başlangıç noktasıdır.")
        if entry_exit:
            ee = entry_exit
            ec1, ec2, ec3 = st.columns(3)
            with ec1:
                giris = f"{ee['giriş_bölgesi'][0]:,.2f} – {ee['giriş_bölgesi'][1]:,.2f}" if ee.get("giriş_bölgesi") else "—"
                st.markdown(
                    f"<div class='level-card'><div class='level-lbl'>YÖN</div>"
                    f"<div class='level-val'>{ee['yön']}</div><br>"
                    f"<div class='level-row'><span class='level-lbl'>Giriş bölgesi</span>"
                    f"<span class='level-val'>{giris}</span></div></div>",
                    unsafe_allow_html=True,
                )
            with ec2:
                h1 = f"{ee['hedef_1']:,.2f}" if ee.get("hedef_1") else "—"
                h2 = f"{ee['hedef_2']:,.2f}" if ee.get("hedef_2") else "—"
                st.markdown(
                    f"<div class='level-card'>"
                    f"<div class='level-row'><span class='level-lbl'>🎯 Hedef 1</span><span class='level-val' style='color:#16a34a'>{h1}</span></div>"
                    f"<div class='level-row'><span class='level-lbl'>🎯 Hedef 2</span><span class='level-val' style='color:#16a34a'>{h2}</span></div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with ec3:
                sl = f"{ee['stop_loss']:,.2f}" if ee.get("stop_loss") else "—"
                rr = ee.get("risk_odul")
                rr_txt = f"{rr}:1" if rr else "—"
                st.markdown(
                    f"<div class='level-card'>"
                    f"<div class='level-row'><span class='level-lbl'>🛑 Stop-Loss</span><span class='level-val' style='color:#ef4444'>{sl}</span></div>"
                    f"<div class='level-row'><span class='level-lbl'>⚖️ Risk/Ödül</span><span class='level-val'>{rr_txt}</span></div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            st.caption(f"💡 {ee['not']}")
        else:
            st.info("Seviyeler için yeterli veri yok (çok kısa fiyat geçmişi).")

        st.write("")

        # ---------------- DETAY BUTONU ----------------
        show_detail = st.toggle("🔍 Tüm göstergelerin detayını göster", value=False)

        if show_detail:
            cats = {}
            for s in signals:
                cats.setdefault(s["kategori"], []).append(s)

            for kategori, items in cats.items():
                with st.expander(f"**{kategori}** ({len(items)} gösterge)", expanded=True):
                    for it in items:
                        cols = st.columns([2.2, 1.6, 0.9, 3.3])
                        cols[0].markdown(f"**{it['gösterge']}**")
                        cols[1].markdown(it["değer"])
                        cols[2].markdown(f"<span class='sig-{it['sinyal']}'>{it['sinyal']}</span>", unsafe_allow_html=True)
                        cols[3].markdown(f"<span style='color:#8a8f98'>{it['yorum']}</span>", unsafe_allow_html=True)
        else:
            st.caption("Detaylı gösterge tablosu için yukarıdaki anahtarı açın.")

        st.markdown(
            "<div class='disclaimer'>Bu panel yalnızca yaygın teknik analiz kurallarının mekanik bir "
            "uygulamasıdır; yatırım danışmanlığı kapsamında değildir ve tek başına alım-satım kararı "
            "için kullanılmamalıdır. Teknik analizin öngörü gücü akademik literatürde tartışmalıdır. "
            "Veriler gecikmeli olabilir.</div>",
            unsafe_allow_html=True,
        )

    # ======================================================================
    # SEKME 2 — ANALİST GÖRÜŞLERİ
    # ======================================================================
    with tab_analist:
        if not analyst or not analyst.get("veri_var_mi"):
            st.info(
                "Bu hisse için Yahoo Finance üzerinde uluslararası analist kapsamı bulunamadı. "
                "Bu durum özellikle **BIST hisselerinde** yaygındır — büyük uluslararası "
                "aracı kurumların çoğu Türk hisselerini kapsam dışında tutar. Global hisselerde "
                "(AAPL, MSFT, NVDA gibi) bu sekme genelde dolu gelir."
            )
        else:
            colA, colB = st.columns([1, 1.4])
            with colA:
                if analyst.get("konsensus"):
                    ccolor = CONSENSUS_COLOR.get(analyst["konsensus"], "#9ca3af")
                    st.markdown(
                        f"<div class='level-card' style='text-align:center'>"
                        f"<div class='level-lbl'>ANALİST KONSENSÜSÜ</div>"
                        f"<div style='font-size:1.8rem;font-weight:800;color:{ccolor}'>{analyst['konsensus']}</div>"
                        f"</div>", unsafe_allow_html=True,
                    )
                if analyst.get("analist_sayısı"):
                    st.caption(f"👥 {analyst['analist_sayısı']} analist kapsıyor")

            with colB:
                pt = analyst.get("fiyat_hedefi")
                if pt and pt.get("mean"):
                    upside = (pt["mean"] / price - 1) * 100
                    st.markdown(
                        f"<div class='level-card'>"
                        f"<div class='level-row'><span class='level-lbl'>Ortalama Hedef</span><span class='level-val'>{pt['mean']:,.2f} ({upside:+.1f}%)</span></div>"
                        f"<div class='level-row'><span class='level-lbl'>En Düşük Hedef</span><span class='level-val'>{pt.get('low', '—')}</span></div>"
                        f"<div class='level-row'><span class='level-lbl'>En Yüksek Hedef</span><span class='level-val'>{pt.get('high', '—')}</span></div>"
                        f"</div>", unsafe_allow_html=True,
                    )

            st.write("")
            trend_df = analyst.get("trend_tablosu")
            if trend_df is not None and not trend_df.empty:
                st.markdown("**📈 Zaman İçinde Tavsiye Dağılımı**")
                st.dataframe(trend_df, use_container_width=True, hide_index=True)

            ud_df = analyst.get("son_degisiklikler")
            if ud_df is not None and not ud_df.empty:
                st.markdown("**🔄 Son Not Değişiklikleri**")
                st.dataframe(ud_df, use_container_width=True, hide_index=True)

            st.caption(
                "Kaynak: Yahoo Finance (uluslararası aracı kurum/analist verileri). "
                "Analist hedef fiyatları da tahmindir, garanti değildir."
            )

        # ---------------- FINNHUB (İKİNCİ, BAĞIMSIZ GLOBAL KAYNAK) ----------------
        st.divider()
        st.markdown("**🔬 Finnhub — İkinci Kaynak (çapraz kontrol, opsiyonel)**")
        st.caption(
            "Yahoo'dan bağımsız, ikinci bir analist tavsiye trendi kaynağı. Esas olarak "
            "global hisselerde veri döner; BIST hisselerinde genelde bulunmaz. "
            "Ücretsiz anahtar: finnhub.io → Get free API key."
        )
        finnhub_key = st.text_input("Finnhub API anahtarı (opsiyonel)", type="password",
                                     key="finnhub_key_input")
        if st.button("🔍 Finnhub'da Kontrol Et"):
            fh = fetch_finnhub_recommendations(finnhub_key, resolved.replace(".IS", ""))
            if fh["veri_var_mi"]:
                st.dataframe(pd.DataFrame(fh["trend_tablosu"]), use_container_width=True, hide_index=True)
            else:
                st.info(f"ℹ️ {fh['hata']}")

        # ---------------- HIZLI ERİŞİM LİNKLERİ ----------------
        st.divider()
        st.markdown("**🔗 Hızlı Erişim — Diğer Kaynaklarda Kontrol Et**")
        st.caption(
            "Bu linkler veri çekmez, sadece ilgili sitenin bu hisseye ait sayfasını yeni "
            "sekmede açar — birden fazla kaynağı tek tıkla kendin karşılaştırabilirsin."
        )
        quick_market = "bist" if resolved.upper().endswith(".IS") else "global"
        base_ticker = resolved.replace(".IS", "").replace(".is", "")
        links = build_quick_links(base_ticker, quick_market)
        link_cols = st.columns(len(links))
        for col, link in zip(link_cols, links):
            with col:
                st.link_button(link["etiket"], link["url"], use_container_width=True)

    # ======================================================================
    # SEKME 3 — AI'YA SOR
    # ======================================================================
    with tab_ai:
        st.markdown(
            "Bu bölüm, panelde zaten hesaplanmış olan teknik göstergeleri, giriş/çıkış "
            "seviyelerini ve (varsa) analist verilerini **Claude** (Anthropic) modeline "
            "bağlam olarak verir ve doğal dilde bir özet/yorum ister. **Not:** Hiçbir "
            "yapay zeka modeli piyasayı güvenilir biçimde tahmin edemez — burada AI, "
            "zaten elindeki sayısal veriyi anlaşılır bir dile çeviriyor, kehanet üretmiyor."
        )

        api_key = st.text_input(
            "Anthropic API anahtarı", type="password",
            placeholder="sk-ant-...",
            help="console.anthropic.com adresinden alınır. Sadece bu oturumda tutulur, diske yazılmaz.",
        )
        question = st.text_area(
            "Sorunuz",
            value=f"{resolved} için teknik görünümü ve varsa analist görüşlerini özetler misin? "
                  f"Sinyaller arasında dikkat çeken bir çelişki var mı?",
            height=90,
        )
        ask_btn = st.button("🤖 AI'ya Sor", type="primary")

        if ask_btn:
            if not api_key:
                st.warning("Devam etmek için bir Anthropic API anahtarı girmelisiniz.")
            else:
                try:
                    with st.spinner("Claude yanıtı hazırlıyor..."):
                        ctx = build_context(resolved, price, summary, signals, entry_exit, analyst)
                        answer = ask_ai(api_key, question, ctx)
                    st.session_state["ai_answer"] = answer
                except ValueError as e:
                    st.error(f"⚠️ {e}")

        if st.session_state.get("ai_answer"):
            st.markdown(f"<div class='ai-bubble'>{st.session_state['ai_answer']}</div>", unsafe_allow_html=True)

else:
    st.info("Bir hisse kodu girip **Analiz Et** butonuna basın.")
