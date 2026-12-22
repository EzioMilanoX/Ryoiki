"""Os testes nunca leem nem gravam a técnica própria de verdade do jogador, e todos começam
falando de teclas (o dispositivo da HUD é um estado só para o jogo inteiro)."""

import pytest

from ryoiki import dispositivo


@pytest.fixture(autouse=True)
def _pasta_do_jogador_isolada(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))


@pytest.fixture(autouse=True)
def _comeca_no_teclado():
    dispositivo.usar(dispositivo.TECLADO)
    yield
    dispositivo.usar(dispositivo.TECLADO)
