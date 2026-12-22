"""Gera os sons do jogo (`ryoiki/data/sons/`): efeitos curtos sintetizados com numpy, em WAV
mono de 16 bits, e o `sons.json` (no formato do banco de áudio da engine, com o volume).

Mesmo caminho dos sprites: o jogo não depende do numpy para tocar, só registra os arquivos
(`ryoiki/som.py`). Cada som é normalizado (pico 0,9) e ganha 3 ms de fade nas pontas, para
não estalar. Os timbres e volumes são um primeiro chute: precisam de ouvido.

Rodar: python tools/gerar_sons.py
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

PASTA = Path(__file__).resolve().parent.parent / "ryoiki" / "data" / "sons"
TAXA = 22050  # Hz: sobra para o brilho agudo do Kokusen (até ~5 kHz)
PICO = 0.9
FADE = 0.003  # s nas pontas


def tempo(duracao: float) -> np.ndarray:
    return np.arange(int(TAXA * duracao), dtype=np.float64) / TAXA


def decai(t: np.ndarray, meia_vida: float) -> np.ndarray:
    return np.power(0.5, t / meia_vida)


def seno(freq, t: np.ndarray) -> np.ndarray:
    """Um seno de frequência fixa ou variável (a fase acumula, sem saltos)."""
    f = np.broadcast_to(np.asarray(freq, dtype=np.float64), t.shape)
    return np.sin(2 * np.pi * np.cumsum(f) / TAXA)


def varrer(f0: float, f1: float, t: np.ndarray) -> np.ndarray:
    """A frequência indo de f0 a f1 (exponencial: soa como queda ou subida natural)."""
    return f0 * np.power(f1 / f0, t / max(t[-1], 1e-9))


def ruido(n: int, semente: int) -> np.ndarray:
    return np.random.default_rng(semente).uniform(-1.0, 1.0, n)


def filtrar(x: np.ndarray, graves: float = 0.0, agudos: float = 0.0) -> np.ndarray:
    """Passa-faixa suave no domínio da frequência: corta abaixo de `graves` e acima de
    `agudos` (0 = não corta), com queda de 4ª ordem."""
    espectro = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / TAXA)
    ganho = np.ones_like(f)
    if agudos:
        ganho /= 1 + (f / agudos) ** 4
    if graves:
        ganho *= (f / graves) ** 4 / (1 + (f / graves) ** 4)
    return np.fft.irfft(espectro * ganho, len(x))


def finalizar(x: np.ndarray) -> np.ndarray:
    """Pico em 0,9 e 3 ms de fade nas pontas."""
    x = np.array(x, dtype=np.float64)
    n = min(int(TAXA * FADE), len(x) // 2)
    if n:  # o fade antes de normalizar: um pico no começo não fica abaixo de 0,9
        rampa = np.linspace(0.0, 1.0, n)
        x[:n] *= rampa
        x[-n:] *= rampa[::-1]
    pico = np.max(np.abs(x)) or 1.0
    return x / pico * PICO


# ----------------------------------------------------------------------------- os sons


def impacto(passo: int) -> np.ndarray:
    """O soco: um grave que cai (70 a 180 Hz), ruído filtrado e um tom que sobe no combo."""
    dur = 0.2 if passo == 3 else 0.14
    t = tempo(dur)
    grave = seno(varrer(180 - 20 * passo, 70 - 8 * passo, t), t) * decai(t, 0.035 + 0.01 * passo)
    soco = filtrar(ruido(len(t), 10 + passo), agudos=1800) * decai(t, 0.012)
    tom = seno((330, 392, 494)[passo - 1], t) * decai(t, 0.03) * 0.25
    return finalizar(grave + 1.4 * soco + tom)


def kokusen() -> np.ndarray:
    """O Clarão Negro: um estalo grave e longo, e um brilho agudo só nos primeiros 15 ms."""
    t = tempo(0.5)
    grave = seno(varrer(120, 38, t), t) * decai(t, 0.09)
    sub = seno(varrer(60, 30, t), t) * decai(t, 0.14) * 0.6
    estalo = filtrar(ruido(len(t), 7), agudos=3000) * decai(t, 0.006) * 1.6
    brilho = (seno(3520, t) + 0.6 * seno(5274, t)) * (t < 0.015) * decai(t, 0.006) * 0.5
    return finalizar(grave + sub + estalo + brilho)


def esquiva() -> np.ndarray:
    """O vento da esquiva: ruído com o filtro subindo, entra e sai suave."""
    t = tempo(0.16)
    ar = filtrar(ruido(len(t), 3), graves=500, agudos=2600)
    return finalizar(ar * np.sin(np.pi * t / t[-1]) ** 2)


def tecnica() -> np.ndarray:
    """A técnica sai: um zumbido que sobe com um tremor rápido."""
    t = tempo(0.24)
    f = varrer(260, 880, t) * (1 + 0.04 * np.sin(2 * np.pi * 28 * t))
    corpo = seno(f, t) + 0.3 * seno(f * 2, t)
    chiado = filtrar(ruido(len(t), 4), graves=2000) * 0.15
    return finalizar((corpo + chiado) * decai(t, 0.08))


def energia_cheia() -> np.ndarray:
    """A barra encheu: dois sinos, o segundo uma quinta acima."""
    t = tempo(0.45)
    um = seno(660, t) * decai(t, 0.09)
    dois = seno(990, t) * decai(np.maximum(t - 0.08, 0), 0.12) * (t >= 0.08)
    return finalizar(um + dois + 0.2 * seno(1980, t) * decai(t, 0.05))


def aviso() -> np.ndarray:
    """O chefe vai atacar: um rosnado grave (duas notas perto que batem)."""
    t = tempo(0.36)
    rosnado = np.sign(seno(70, t)) + np.sign(seno(73.5, t))
    entra = np.minimum(1.0, t / 0.05)
    return finalizar(filtrar(rosnado, agudos=500) * entra * decai(t, 0.12))


def canto() -> np.ndarray:
    """O canto do domínio sendo entoado: um zumbido de vozes graves que cresce."""
    t = tempo(1.2)
    vozes = sum(
        seno(f * (1 + 0.006 * np.sin(2 * np.pi * v * t)), t) / (i + 1)
        for i, (f, v) in enumerate(((110, 4.2), (165, 5.1), (220, 3.7), (330, 6.3)))
    )
    envelope = np.minimum(1.0, t / 0.35) * np.minimum(1.0, (t[-1] - t) / 0.3)
    tremolo = 0.8 + 0.2 * np.sin(2 * np.pi * 5 * t)
    return finalizar(filtrar(vozes, agudos=1400) * envelope * tremolo)


def dominio() -> np.ndarray:
    """領域展開: um estrondo que cai muito grave, ruído que incha e um brilho por cima."""
    t = tempo(1.0)
    estrondo = seno(varrer(90, 32, t), t) * decai(t, 0.25)
    ar = filtrar(ruido(len(t), 5), agudos=900) * np.minimum(1.0, t / 0.08) * decai(t, 0.2)
    brilho = (seno(1760, t) + seno(2637, t)) * decai(t, 0.3) * 0.08
    return finalizar(estrondo + 0.7 * ar + brilho)


def choque() -> np.ndarray:
    """O choque de domínios: duas notas que brigam, metal e ruído."""
    t = tempo(0.6)
    briga = seno(233, t) + seno(247, t) + 0.5 * seno(466 * 1.01, t)
    metal = sum(seno(f, t) * 0.2 for f in (1131, 1597, 2213)) * decai(t, 0.08)
    estouro = filtrar(ruido(len(t), 6), agudos=2500) * decai(t, 0.02)
    return finalizar((briga * decai(t, 0.18)) + metal + estouro)


def ferido() -> np.ndarray:
    """O jogador apanha: uma pancada abafada."""
    t = tempo(0.16)
    baque = seno(varrer(95, 48, t), t) * decai(t, 0.04)
    abafado = filtrar(ruido(len(t), 8), agudos=800) * decai(t, 0.02)
    return finalizar(baque + abafado)


# id: (a síntese, o volume no jogo)
SONS = {
    "impacto_1": (lambda: impacto(1), 0.55),
    "impacto_2": (lambda: impacto(2), 0.6),
    "impacto_3": (lambda: impacto(3), 0.7),
    "kokusen": (kokusen, 0.9),
    "esquiva": (esquiva, 0.35),
    "tecnica": (tecnica, 0.4),
    "energia_cheia": (energia_cheia, 0.35),
    "aviso": (aviso, 0.5),
    "canto": (canto, 0.5),
    "dominio": (dominio, 0.8),
    "choque": (choque, 0.7),
    "ferido": (ferido, 0.6),
}


def gravar_wav(caminho: Path, x: np.ndarray) -> None:
    amostras = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(amostras.tobytes())


def gerar(pasta: Path = PASTA) -> dict:
    pasta.mkdir(parents=True, exist_ok=True)
    banco = {}
    for sid, (sintese, volume) in SONS.items():
        gravar_wav(pasta / f"{sid}.wav", sintese())
        banco[sid] = {"type": "file", "path": f"{sid}.wav", "volume": volume}
    (pasta / "sons.json").write_text(
        json.dumps(banco, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return banco


if __name__ == "__main__":
    banco = gerar()
    print(f"{len(banco)} sons em {PASTA}")
