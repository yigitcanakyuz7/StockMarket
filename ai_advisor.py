# -*- coding: utf-8 -*-
"""
ai_advisor.py
--------------
Panelde hesaplanan teknik göstergeleri, giriş/çıkış seviyelerini ve
analist verilerini bağlam olarak Anthropic'in Claude modeline gönderip
kullanıcının sorusuna doğal dilde bir sentez/yorum döndürür.

ÖNEMLİ — dürüstlük notu: Bu modül bir "borsa kehanet motoru" değildir.
Genel amaçlı bir dil modeli (Claude), zaten panelde hesaplanmış olan
verileri okuyup senin için özetler/yorumlar; kendi başına canlı piyasa
bilgisine ya da geleceğe dair bir öngörü gücüne sahip değildir. Hiçbir
yapay zeka modelinin "en güvenilir borsa tahmincisi" olduğuna dair
bilimsel bir konsensüs yoktur — bu modülün değeri, elindeki sayısal
veriyi anlaşılır, dengeli bir dile çevirmesindedir.

Kullanmak için: https://console.anthropic.com adresinden bir API
anahtarı almanız ve panelde ilgili kutuya girmeniz gerekir. Anahtar
sadece bu oturumda (session_state) tutulur, diske yazılmaz.
"""

from __future__ import annotations
import pandas as pd

DEFAULT_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = """Sen, kullanıcıya sunulan bir teknik analiz panelindeki
verileri okuyup yorumlayan bir finansal veri analiz asistanısın.

Kurallar:
- SADECE sana bağlam olarak verilen veriyi (göstergeler, seviyeler, analist
  verileri) kullan. Kendi hafızandan güncel fiyat, haber ya da olay uydurma.
- Kesin "al" / "sat" emri verme; verideki eğilimleri, çelişkileri ve riskleri
  dengeli biçimde açıkla. Yatırım tavsiyesi verme yetkin yok.
- Teknik analizin öngörü gücünün akademik literatürde tartışmalı olduğunu
  unutma; gerektiğinde bu belirsizliği belirt.
- Türkçe, açık ve öz yaz. Gereksiz tekrar ve doldurma cümlelerden kaçın.
- Cevabının sonunda tek cümlelik bir hatırlatma ekle: bunun yatırım
  danışmanlığı olmadığını belirt.
"""


def build_context(ticker: str, price: float, summary: dict,
                   signals: list[dict], entry_exit: dict | None,
                   analyst: dict | None) -> str:
    lines = [f"HİSSE: {ticker}", f"GÜNCEL FİYAT: {price:,.2f}", ""]

    lines.append(f"GENEL TEKNİK SKOR: {summary['etiket']} "
                 f"(skor {summary['skor']}, {summary['al']} AL / "
                 f"{summary['nötr']} NÖTR / {summary['sat']} SAT sinyali, "
                 f"toplam {summary['toplam_gösterge']} gösterge)")
    lines.append("")

    lines.append("GÖSTERGE DETAYLARI:")
    for s in signals:
        lines.append(f"- [{s['kategori']}] {s['gösterge']}: {s['değer']} → {s['sinyal']} ({s['yorum']})")
    lines.append("")

    if entry_exit:
        lines.append("POTANSİYEL GİRİŞ/ÇIKIŞ SEVİYELERİ (mekanik hesaplama, garanti değil):")
        lines.append(f"- Yön: {entry_exit.get('yön')}")
        if entry_exit.get("giriş_bölgesi"):
            lines.append(f"- Giriş bölgesi: {entry_exit['giriş_bölgesi']}")
        lines.append(f"- Hedef 1: {entry_exit.get('hedef_1')}")
        if entry_exit.get("hedef_2"):
            lines.append(f"- Hedef 2: {entry_exit.get('hedef_2')}")
        lines.append(f"- Stop-loss: {entry_exit.get('stop_loss')}")
        if entry_exit.get("risk_odul"):
            lines.append(f"- Risk/Ödül oranı: {entry_exit['risk_odul']}")
        lines.append("")

    if analyst and analyst.get("veri_var_mi"):
        lines.append("ANALİST VERİLERİ:")
        if analyst.get("konsensus"):
            lines.append(f"- Konsensus: {analyst['konsensus']}")
        if analyst.get("fiyat_hedefi"):
            pt = analyst["fiyat_hedefi"]
            lines.append(f"- Fiyat hedefleri: ortalama {pt.get('mean')}, "
                         f"düşük {pt.get('low')}, yüksek {pt.get('high')}")
        if analyst.get("analist_sayısı"):
            lines.append(f"- Analist sayısı: {analyst['analist_sayısı']}")
    else:
        lines.append("ANALİST VERİLERİ: Bu hisse için uluslararası analist kapsamı bulunamadı.")

    return "\n".join(lines)


def ask_ai(api_key: str, question: str, context_text: str, model: str = DEFAULT_MODEL) -> str:
    """
    Claude API'sine bağlam + kullanıcı sorusunu gönderir, metin cevabı döndürür.
    Hata durumunda anlamlı bir Türkçe mesajla ValueError fırlatır.
    """
    if not api_key or not api_key.strip():
        raise ValueError("API anahtarı boş. Lütfen console.anthropic.com üzerinden bir anahtar girin.")

    try:
        from anthropic import Anthropic, AuthenticationError, APIError, RateLimitError
    except ImportError as e:
        raise ValueError("`anthropic` paketi kurulu değil. `pip install anthropic` çalıştırın.") from e

    client = Anthropic(api_key=api_key.strip())
    user_message = f"{context_text}\n\nSORU: {question.strip()}"

    try:
        resp = client.messages.create(
            model=model,
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
    except AuthenticationError as e:
        raise ValueError("API anahtarı geçersiz görünüyor. console.anthropic.com üzerinden kontrol edin.") from e
    except RateLimitError as e:
        raise ValueError("API kullanım limiti/kotası aşıldı. Birazdan tekrar deneyin.") from e
    except APIError as e:
        raise ValueError(f"Anthropic API hatası: {e}") from e
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"Beklenmeyen hata: {e}") from e

    text_parts = [block.text for block in resp.content if getattr(block, "type", None) == "text"]
    return "\n".join(text_parts).strip() or "(Model boş bir cevap döndürdü.)"
