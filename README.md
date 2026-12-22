# Ryoiki

Acao top-down de Jujutsu: tecnicas montadas por blocos, Kokusen no timing e choque de dominios.

## Jogar

Baixe o `Ryoiki-windows.zip` da página de [Releases](https://github.com/EzioMilanoX/Ryoiki/releases), extraia e abra `Ryoiki/Ryoiki.exe`.

| Ação | Teclado | Controle |
|---|---|---|
| Andar | WASD / setas | direcional |
| Golpe / reforço | botão esquerdo, J / botão direito, L | X / Y |
| Esquiva | Espaço, K | A |
| Técnica 1 / 2 | E / Q | RB / LB |
| Técnica Reversa | R (segurar) | B |
| Domínio / Domínio Simples | F / C (segurar) | Back / Y (segurar, sob o domínio dele) |
| Trocar técnica | Tab | |
| Pausa | Esc | Start |

A ajuda na tela mostra as teclas ou os botões do controle, conforme o último usado.

## O que tem

- **Lutar:** uma luta avulsa contra o chefe escolhido no título, com a técnica escolhida.
- **Rota:** os chefes em sequência, cada vez mais fortes; a vida passa de uma luta para a
  outra com cura parcial, e entre elas escolhe-se 1 de 3 recompensas (bênçãos e votos).
- **Oficina:** monte a sua técnica com blocos (uma forma e até 3 efeitos por golpe, nome e
  cor). Ela aparece no título como as outras e tem um domínio próprio.

Os avisos do chefe no chão têm forma além da cor: borda simples dá para esquivar; borda
dupla com hachura é o acerto garantido do domínio (só o Domínio Simples anula).

## Rodar do código

```bash
pip install -r requirements.txt
python -m ryoiki        # ou: run.bat
```

O executável sai de `python -m PyInstaller ryoiki.spec` (em `dist/Ryoiki/`).

## Desenvolvimento

```bash
pytest            # testes
ruff check .      # lint
ruff format .     # formatação
```

## Estrutura

```
ryoiki/        código do pacote
tests/           testes (pytest)
run.bat          atalho para rodar no Windows
```
