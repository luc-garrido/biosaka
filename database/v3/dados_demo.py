"""Cria os dados de demonstracao usados na apresentacao.

Cria (ou reaproveita, se ja existirem) uma conta de apicultor, um apiario, tres colmeias
e algumas inspecoes, incluindo uma com manejo. Nao altera o dataset importado nem
registros de outras contas. Pode ser executado varias vezes sem duplicar nada.

Uso, na raiz do repositorio, com o MySQL ligado:
    .venv/Scripts/python.exe database/v3/dados_demo.py --senha "uma-senha-de-8-ou-mais"

A senha nao fica gravada no repositorio: ela e passada na hora (ou pela variavel
BIOSAKA_DEMO_SENHA) e guardada no banco apenas como hash scrypt.
"""
import argparse
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select  # noqa: E402

from backend.app.auth import gerar_hash  # noqa: E402
from backend.app.banco import Apiario, Colmeia, Inspecao, SessionLocal, Usuario  # noqa: E402

APIARIO = {"nome": "Sítio Boa Vista", "localizacao": "Campinas - SP"}
COLMEIAS = [
    {"codigo": "COL-001", "especie_abelha": "Abelha-europeia (Apis Mellifera)",
     "data_instalacao": date(2025, 3, 12), "situacao": "ativa", "peso_tara_kg": Decimal("12.500")},
    {"codigo": "COL-002", "especie_abelha": "Jataí (Tetragonisca Angustula)",
     "data_instalacao": date(2025, 5, 20), "situacao": "em_observacao", "peso_tara_kg": None},
    {"codigo": "COL-003", "especie_abelha": "Mandaçaia (Melipona Quadrifasciata)",
     "data_instalacao": date(2025, 8, 2), "situacao": "inativa", "peso_tara_kg": None},
]
# (codigo da colmeia, dias atras, campos da inspecao)
INSPECOES = [
    ("COL-001", 20, dict(forca_enxame="forte", postura="observada", reserva_alimentar="adequada",
                         observacoes="Melgueira quase cheia.")),
    ("COL-001", 6, dict(forca_enxame="forte", postura="observada", reserva_alimentar="adequada",
                        houve_manejo=True, observacoes="Colheita de uma melgueira.")),
    ("COL-002", 10, dict(forca_enxame="media", postura="nao_observada", reserva_alimentar="baixa",
                         observacoes="Pouca reserva; acompanhar.")),
]


def obter_ou_criar(db, modelo, filtro, campos):
    registro = db.scalar(select(modelo).filter_by(**filtro))
    if registro is None:
        registro = modelo(**filtro, **campos)
        db.add(registro)
        db.flush()
        return registro, True
    return registro, False


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nome", default="Apicultor Demo")
    parser.add_argument("--email", default="demo@biosaka.com.br")
    parser.add_argument("--telefone", default="+5511912340001")
    parser.add_argument("--senha", default=os.environ.get("BIOSAKA_DEMO_SENHA"))
    args = parser.parse_args()
    if not args.senha or len(args.senha) < 8:
        parser.error("informe --senha (ou BIOSAKA_DEMO_SENHA) com pelo menos 8 caracteres")

    hoje = date.today()
    criados = []
    with SessionLocal() as db, db.begin():
        usuario, novo = obter_ou_criar(db, Usuario, {"email": args.email},
                                       {"nome": args.nome, "telefone": args.telefone,
                                        "senha_hash": gerar_hash(args.senha)})
        criados.append(("conta", args.email, novo))
        apiario, novo = obter_ou_criar(db, Apiario, {"usuario_id": usuario.id, "nome": APIARIO["nome"]},
                                       {"localizacao": APIARIO["localizacao"]})
        criados.append(("apiario", apiario.nome, novo))
        por_codigo = {}
        for dados in COLMEIAS:
            campos = {k: v for k, v in dados.items() if k != "codigo"}
            colmeia, novo = obter_ou_criar(db, Colmeia, {"apiario_id": apiario.id, "codigo": dados["codigo"]}, campos)
            por_codigo[colmeia.codigo] = colmeia
            criados.append(("colmeia", colmeia.codigo, novo))
        for codigo, dias, campos in INSPECOES:
            filtro = {"colmeia_id": por_codigo[codigo].id, "data_inspecao": hoje - timedelta(days=dias)}
            _, novo = obter_ou_criar(db, Inspecao, filtro, campos)
            criados.append(("inspecao", f"{codigo} em {filtro['data_inspecao']:%d/%m/%Y}", novo))

    for tipo, nome, novo in criados:
        print(f"{'criado' if novo else 'ja existia'}: {tipo} {nome}")
    print(f"\nEntre em http://127.0.0.1:5173/login.html com {args.email} e a senha informada.")


if __name__ == "__main__":
    main()
