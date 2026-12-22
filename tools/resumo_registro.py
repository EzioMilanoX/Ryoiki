"""Resume o registro de luta (`sessao.jsonl`, na pasta do save) por chefe: duração, vitórias,
taxa do Kokusen, de onde vem o dano, esquivas, energia, domínios e choques. Marca as lutas
curtas ou longas demais (limites em `ryoiki/data/registro.json`, chutes).

Só lê e mostra: não ajusta nada (calibrar é só quando o Enzo pedir).

Rodar: python tools/resumo_registro.py [arquivo.jsonl]
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from ouroboros.bootstrap.session_log import read_session_log  # noqa: E402

from ryoiki import registro  # noqa: E402


def lutas(eventos: list[dict]) -> list[dict]:
    return [e for e in eventos if e.get("tipo") == "luta"]


def fora_do_tempo(luta: dict, curta: float, longa: float) -> str:
    """'curta', 'longa' ou '' (lutas abandonadas não contam: pararam no meio)."""
    if luta.get("resultado") == "abandonou":
        return ""
    if luta["duracao"] < curta:
        return "curta"
    if luta["duracao"] > longa:
        return "longa"
    return ""


def resumir(eventos: list[dict], curta: float = 35, longa: float = 110) -> dict:
    """Por chefe: os números de calibragem. Devolve um dict (o texto sai de `texto`)."""
    por_chefe: dict[str, list[dict]] = defaultdict(list)
    for luta in lutas(eventos):
        por_chefe[luta["chefe"]].append(luta)
    resumo = {}
    for chefe, ls in sorted(por_chefe.items()):
        terminadas = [x for x in ls if x["resultado"] != "abandonou"]
        duracoes = [x["duracao"] for x in terminadas]
        tentados = sum(x["kokusen_tentados"] for x in ls)
        acertados = sum(x["kokusen_acertados"] for x in ls)
        recebido: dict[str, float] = defaultdict(float)
        for x in ls:
            for fonte, v in x["dano_recebido"].items():
                recebido[fonte] += v
        choques = [c for x in ls for c in x.get("choques", [])]
        resumo[chefe] = {
            "lutas": len(ls),
            "venceu": sum(x["resultado"] == "venceu" for x in ls),
            "perdeu": sum(x["resultado"] == "perdeu" for x in ls),
            "abandonou": sum(x["resultado"] == "abandonou" for x in ls),
            "duracao_media": round(statistics.mean(duracoes), 1) if duracoes else None,
            "duracao_mediana": round(statistics.median(duracoes), 1) if duracoes else None,
            "kokusen_taxa": round(acertados / tentados, 2) if tentados else None,
            "kokusen": f"{acertados}/{tentados}",
            "dano_recebido": {k: round(v, 1) for k, v in sorted(recebido.items())},
            "esquivas_media": round(statistics.mean(x["esquivas"] for x in ls), 1),
            "energia_media": round(statistics.mean(x["energia_media"] for x in ls), 1),
            "dominios_chefe_media": round(statistics.mean(x["dominios_chefe"] for x in ls), 1),
            "choques": f"{sum(c['venceu'] for c in choques)}/{len(choques)} vencidos",
            "choques_como": dict(
                sorted(
                    {
                        como: sum(c["como"] == como for c in choques)
                        for como in {c["como"] for c in choques}
                    }.items()
                )
            ),
            "fora_do_tempo": [
                (x["duracao"], marca)
                for x in terminadas
                if (marca := fora_do_tempo(x, curta, longa))
            ],
        }
    return resumo


def texto(resumo: dict) -> str:
    if not resumo:
        return "Nenhuma luta registrada ainda."
    linhas = []
    for chefe, r in resumo.items():
        linhas.append(
            f"== {chefe}: {r['lutas']} lutas ({r['venceu']} V, {r['perdeu']} D, "
            f"{r['abandonou']} abandonadas)"
        )
        for k, v in r.items():
            if k not in ("lutas", "venceu", "perdeu", "abandonou"):
                linhas.append(f"   {k}: {v}")
    return "\n".join(linhas)


def main(argv: list[str]) -> int:
    nomes = [a for a in argv[1:] if not a.startswith("--")]
    arquivo = Path(nomes[0]) if nomes else registro.caminho()
    cfg = registro.config()
    resumo = resumir(read_session_log(arquivo), cfg["curta"], cfg["longa"])
    print(f"{arquivo}\n" + texto(resumo))
    if "--json" in argv:
        print(json.dumps(resumo, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
