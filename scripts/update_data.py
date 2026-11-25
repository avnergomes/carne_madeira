"""Regenera data/carne.json e data/madeira.json a partir da API SIDRA (IBGE).

carne   = Tabela 74 (PPM, produção de origem animal), v215 Valor da produção (R$ mil), c80 Total
madeira = Tabela 291 (PEVS, silvicultura), v143 Valor da produção (R$ mil), c194 Total
Municípios do PR, de 2013 até o último ano comum às duas tabelas.
SIDRA "-" (zero absoluto) vira 0; "...", "X" e outros não numéricos (sem dado) viram null.

Uso: python scripts/update_data.py [ano_final]
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

ANO_INICIAL = 2013
DATA = Path(__file__).resolve().parent.parent / "data"
TABELAS = {"carne": (74, 215, 80), "madeira": (291, 143, 194)}


def get_json(url, tentativas=4):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # rede instável do IBGE
            if i == tentativas - 1:
                raise
            print(f"  falha ({e}), nova tentativa...", file=sys.stderr)
            time.sleep(5 * (i + 1))


def ultimo_ano(tabela):
    periodos = get_json(f"https://servicodados.ibge.gov.br/api/v3/agregados/{tabela}/periodos")
    return int(periodos[-1]["id"])


def valor(v):
    if v == "-":
        return 0
    try:
        return float(v)
    except ValueError:
        return None  # "...", "X": sem dado


def baixar(tabela, var, classif, anos):
    url = (f"https://apisidra.ibge.gov.br/values/t/{tabela}/n6/in%20n3%2041/v/{var}"
           f"/p/{','.join(map(str, anos))}/c{classif}/0")
    linhas = get_json(url)[1:]
    out = [{
        "cod_ibge": l["D1C"],
        "municipio": l["D1N"].removesuffix(" - PR"),
        "ano": l["D3C"],
        "valor": valor(l["V"]),
    } for l in linhas]
    out.sort(key=lambda x: (x["ano"], x["cod_ibge"]))
    return out


def main():
    fim = int(sys.argv[1]) if len(sys.argv) > 1 else min(ultimo_ano(t) for t, _, _ in TABELAS.values())
    anos = list(range(ANO_INICIAL, fim + 1))
    for nome, (tabela, var, classif) in TABELAS.items():
        dados = baixar(tabela, var, classif, anos)
        por_ano = {a: sum(1 for d in dados if d["ano"] == str(a)) for a in anos}
        assert all(por_ano.values()), f"{nome}: ano sem dados {por_ano}"
        (DATA / f"{nome}.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        print(f"{nome}.json: tabela {tabela}, {anos[0]}-{anos[-1]}, {len(dados)} registros")


if __name__ == "__main__":
    main()
