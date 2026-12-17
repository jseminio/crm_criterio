"""Funil de parceiros (19/10/2026, amostra aprovada por Eduardo): a etapa da relação, os indicadores com a composição,
a conferência dos textos de canal antigos, o fee calculado pelos recebidos e aprovado pelo sócio, e o acesso."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from crm.acesso.entrada import ConfiguracaoDeEntrada
from crm.api.app import criar_app
from crm.db.modelos import (
    GrupoEconomico,
    ImportacaoDeRecebimentos,
    Oportunidade,
    Perfil,
    Recebimento,
    Usuario,
)
from crm.domain import parceiros as regras
from crm.domain.listas import (
    AcordoDoParceiro,
    EtapaDoParceiro,
    LinhaServico,
    MotivoDeIndicacaoRecusada,
    RegraDoFee,
    Situacao,
    TipoCanal,
)

HOJE = date(2026, 10, 19)
CONFIG = ConfiguracaoDeEntrada("t", "c", frozenset({"eduardo@grupocriterio.com.br"}))
ADMIN = {"Authorization": "Bearer eduardo@grupocriterio.com.br|Eduardo Luiz"}
KARINE = {"Authorization": "Bearer karine@grupocriterio.com.br|Karine N"}
SOCIO = {"Authorization": "Bearer bruno@grupocriterio.com.br|Bruno"}


def validar(token: str) -> dict:
    email, nome = token.split("|", 1)
    return {"preferred_username": email, "name": nome}


def indicacao(**campos):
    base = dict(id=1, nome="x", situacao=Situacao.ENVIAR_PROPOSTA, data_colocacao=None, data_aceite=None,
                data_envio_proposta=None, preco_mensal=None, preco_anual=None, indicacao_recebida_em=None,
                indicacao_validada_em=None, indicacao_recusada=None, linha_servico=LinhaServico.C1,
                proxima_acao_em=None, servico=None)
    return SimpleNamespace(**{**base, **campos})


# ------------------------------------------------------------------ regras puras

def test_sem_indicacao_fica_a_etapa_marcada_ou_formalizado_com_contrato():
    assert regras.etapa_do_parceiro(EtapaDoParceiro.QUALIFICADO, AcordoDoParceiro.SEM_ACORDO, [], HOJE) \
        is EtapaDoParceiro.QUALIFICADO
    assert regras.etapa_do_parceiro(EtapaDoParceiro.MAPEADO, AcordoDoParceiro.CONTRATO_ASSINADO, [], HOJE) \
        is EtapaDoParceiro.FORMALIZADO


def test_etapa_sai_das_indicacoes_e_estrategico_vale_sobre_tudo():
    recebida = indicacao(indicacao_recebida_em=date(2026, 9, 1))
    proposta = indicacao(indicacao_recebida_em=date(2026, 9, 1), situacao=Situacao.EM_AVALIACAO)
    velha = indicacao(indicacao_recebida_em=date(2026, 3, 1), situacao=Situacao.ACEITA)
    recusada = indicacao(indicacao_recebida_em=date(2026, 9, 1), indicacao_recusada=MotivoDeIndicacaoRecusada.JA_CLIENTE)
    m, s = EtapaDoParceiro.MAPEADO, AcordoDoParceiro.SEM_ACORDO
    assert regras.etapa_do_parceiro(m, s, [recebida], HOJE) is EtapaDoParceiro.ATIVADO
    assert regras.etapa_do_parceiro(m, s, [recebida, proposta], HOJE) is EtapaDoParceiro.PRODUTIVO
    assert regras.etapa_do_parceiro(m, s, [velha], HOJE) is EtapaDoParceiro.DORMENTE
    assert regras.etapa_do_parceiro(m, s, [recusada], HOJE) is EtapaDoParceiro.MAPEADO  # recusada não conta
    assert regras.etapa_do_parceiro(EtapaDoParceiro.ESTRATEGICO, s, [velha], HOJE) is EtapaDoParceiro.ESTRATEGICO


def test_vinculo_de_12_meses_comeca_na_validacao():
    assert regras.vinculo_ate(indicacao()) is None
    assert regras.vinculo_ate(indicacao(indicacao_validada_em=date(2026, 2, 28))) == date(2027, 2, 28)
    assert regras.vinculo_ate(indicacao(indicacao_validada_em=date(2027, 2, 28))) == date(2028, 2, 28)


def test_fee_recorrente_e_o_primeiro_recebimento_desde_o_aceite_limitado_a_parcela():
    o = indicacao(situacao=Situacao.ACEITA, data_aceite=date(2026, 5, 20), preco_mensal=D("10000"))
    recebidos = [(date(2026, 4, 1), D("3000")), (date(2026, 6, 1), D("12000")), (date(2026, 7, 1), D("10000"))]
    [fee] = regras.calcular_fees(o, recebidos, set())
    assert (fee.regra, fee.competencia, fee.base, fee.calculado) == (
        RegraDoFee.PRIMEIRA_PARCELA, date(2026, 6, 1), D("12000"), D("10000"))
    assert regras.calcular_fees(o, recebidos, {date(2026, 6, 1)}) == []  # uma parcela só


def test_fee_nao_recorrente_e_10_por_cento_ate_o_valor_do_contrato():
    o = indicacao(situacao=Situacao.ACEITA, data_aceite=date(2026, 3, 10), preco_anual=D("110000"),
                  linha_servico=LinhaServico.C2)
    recebidos = [(date(2026, 3, 1), D("50000")), (date(2026, 4, 1), D("50000")), (date(2026, 5, 1), D("50000"))]
    fees = regras.calcular_fees(o, recebidos, {date(2026, 3, 1)})
    assert [(f.competencia, f.calculado) for f in fees] == [(date(2026, 4, 1), D("5000.00")), (date(2026, 5, 1), D("1000.00"))]


def test_sem_fee_fora_do_vinculo_recusada_ou_nao_fechada():
    fora = indicacao(situacao=Situacao.ACEITA, data_aceite=date(2027, 6, 1), preco_mensal=D("1000"),
                     indicacao_validada_em=date(2026, 1, 1))
    recusada = indicacao(situacao=Situacao.ACEITA, data_aceite=date(2026, 6, 1), preco_mensal=D("1000"),
                         indicacao_recusada=MotivoDeIndicacaoRecusada.EM_NEGOCIACAO)
    aberta = indicacao(preco_mensal=D("1000"))
    recebidos = [(date(2027, 6, 1), D("1000")), (date(2026, 6, 1), D("1000"))]
    for o in (fora, recusada, aberta):
        assert regras.calcular_fees(o, recebidos, set()) == []


# ------------------------------------------------------------------ API

@pytest.fixture
def base(engine):
    with Session(engine) as s:
        s.add(Perfil(nome="Administrador", administrador=True, permissoes=[]))
        comercial = Perfil(nome="Comercial", permissoes=["parceiros.ver", "parceiros.editar"])
        socio = Perfil(nome="Sócio", permissoes=["parceiros.ver", "parceiros.aprovar_fee"])
        s.add_all([comercial, socio])
        g1, g2 = GrupoEconomico(nome="Grupo Alfa"), GrupoEconomico(nome="Grupo Beta")
        s.add_all([g1, g2])
        s.flush()
        s.add(Usuario(email="karine@grupocriterio.com.br", perfil_id=comercial.id))
        s.add(Usuario(email="bruno@grupocriterio.com.br", perfil_id=socio.id))
        s.add(Oportunidade(grupo_id=g1.id, nome="BPO Alfa", situacao=Situacao.ACEITA, tipo_canal=TipoCanal.PARCEIROS,
                           canal="Molina", data_colocacao=date(2026, 4, 2), data_aceite=date(2026, 5, 20),
                           preco_mensal=D("12000"), linha_servico=LinhaServico.C1))
        s.add(Oportunidade(grupo_id=g2.id, nome="Contábil Beta", situacao=Situacao.PERDIDA,
                           tipo_canal=TipoCanal.PARCEIROS, canal="Molina", data_colocacao=date(2026, 7, 1)))
        s.add(Oportunidade(grupo_id=g2.id, nome="Consultoria Beta", situacao=Situacao.EM_AVALIACAO,
                           data_colocacao=date(2026, 9, 1)))
        imp = ImportacaoDeRecebimentos(arquivo="omie.xlsx", competencias=["2026-06"], linhas=1, total=D("12000"))
        s.add(imp)
        s.flush()
        s.add(Recebimento(importacao_id=imp.id, grupo_id=g1.id, competencia=date(2026, 6, 1), valor=D("12000")))
        s.commit()


@pytest.fixture
def cliente(engine, base, monkeypatch):
    monkeypatch.setattr("crm.api.parceiros._hoje", lambda: HOJE)
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(fabrica, entrada=CONFIG, validar_token=validar)) as c:
        yield c


def _criar(cliente, nome="Molina", **extra):
    r = cliente.post("/api/parceiros", headers=ADMIN, json={"nome": nome, "tipo_pessoa": "PF", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_conferencia_liga_os_textos_antigos_e_o_funil_conta(cliente):
    molina = _criar(cliente, acordo="Informal, com fee", regra_combinada="1ª parcela, combinada por Eduardo",
                    documento="123.456.789-00")
    assert molina["documento"] == "12345678900"
    [texto] = cliente.get("/api/parceiros/conferencia", headers=ADMIN).json()
    assert (texto["texto"], texto["oportunidades"], texto["sugestao_id"]) == ("Molina", 2, molina["id"])

    detalhe = cliente.post("/api/parceiros/conferencia", headers=ADMIN,
                           json={"texto": "Molina", "parceiro_id": molina["id"]}).json()
    assert {i["nome"] for i in detalhe["indicacoes"]} == {"BPO Alfa", "Contábil Beta"}
    assert detalhe["etapa"] == "Produtivo"
    assert cliente.get("/api/parceiros/conferencia", headers=ADMIN).json() == []

    [linha] = cliente.get("/api/parceiros", headers=ADMIN, params={"hoje": "2026-10-19"}).json()
    assert (linha["etapa"], linha["indicacoes"], linha["fechadas"], linha["mrr"]) == ("Produtivo", 2, 1, "13000.00")

    ind = cliente.get("/api/parceiros/indicadores", headers=ADMIN, params={"hoje": "2026-10-19"}).json()
    assert (ind["ativos"], ind["indicacoes"], ind["conversao"], ind["mrr"], ind["sem_contrato"]) == (
        1, 2, "50.0", "13000.00", 1)
    comp = cliente.get("/api/parceiros/indicadores/composicao", headers=ADMIN,
                       params={"indicador": "mrr", "hoje": "2026-10-19"}).json()
    assert [(c["detalhe"], c["valor"]) for c in comp] == [("BPO Alfa", "13000.00")]


def test_periodo_pela_data_da_indicacao_ou_do_fechamento(cliente):
    molina = _criar(cliente)
    cliente.post("/api/parceiros/conferencia", headers=ADMIN, json={"texto": "Molina", "parceiro_id": molina["id"]})
    julho = {"data_de": "2026-07-01", "data_ate": "2026-07-31", "hoje": "2026-10-19"}
    assert cliente.get("/api/parceiros/indicadores", headers=ADMIN, params=julho).json()["indicacoes"] == 1
    maio = {"data_de": "2026-05-01", "data_ate": "2026-05-31", "data_tipo": "fechamento", "hoje": "2026-10-19"}
    ind = cliente.get("/api/parceiros/indicadores", headers=ADMIN, params=maio).json()
    assert (ind["indicacoes"], ind["mrr"]) == (1, "13000.00")


def test_ligar_indicacao_nova_e_nao_roubar_de_outro_parceiro(cliente):
    gaidao, guto = _criar(cliente, "Gaidão"), _criar(cliente, "Guto")
    [achada] = cliente.get("/api/parceiros/oportunidades", headers=ADMIN, params={"busca": "Consultoria"}).json()
    detalhe = cliente.post(f"/api/parceiros/{gaidao['id']}/indicacoes", headers=ADMIN,
                           json={"oportunidade_id": achada["id"], "recebida_em": "2026-09-01",
                                 "validada_em": "2026-09-03"}).json()
    [i] = detalhe["indicacoes"]
    assert (i["recebida_em"], i["vinculo_ate"], detalhe["etapa"]) == ("2026-09-01", "2027-09-03", "Produtivo")
    r = cliente.post(f"/api/parceiros/{guto['id']}/indicacoes", headers=ADMIN, json={"oportunidade_id": achada["id"]})
    assert r.status_code == 409 and "Gaidão" in r.json()["detail"]

    recusada = cliente.patch(f"/api/parceiros/indicacoes/{achada['id']}", headers=ADMIN,
                             json={"recusada": "Já é cliente"}).json()
    assert recusada["indicacoes"][0]["recusada"] == "Já é cliente" and recusada["etapa"] == "Mapeado"


def test_kanban_so_move_as_etapas_manuais(cliente):
    p = _criar(cliente, "Ficus")
    assert cliente.post(f"/api/parceiros/{p['id']}/etapa", headers=ADMIN, json={"etapa": "Qualificado"}).json()["etapa"] \
        == "Qualificado"
    r = cliente.post(f"/api/parceiros/{p['id']}/etapa", headers=ADMIN, json={"etapa": "Produtivo"})
    assert r.status_code == 422 and "muda sozinha" in r.json()["detail"]
    cliente.patch(f"/api/parceiros/{p['id']}", headers=ADMIN, json={"acordo": "Contrato assinado"})
    r = cliente.post(f"/api/parceiros/{p['id']}/etapa", headers=ADMIN, json={"etapa": "Mapeado"})
    assert r.status_code == 409 and "Formalizado" in r.json()["detail"]


def test_fee_calculado_e_so_o_socio_aprova_e_paga(cliente):
    molina = _criar(cliente)
    cliente.post("/api/parceiros/conferencia", headers=ADMIN, json={"texto": "Molina", "parceiro_id": molina["id"]})
    assert cliente.post("/api/parceiros/fees/calcular", headers=KARINE).json() == {"novos": 1}
    assert cliente.post("/api/parceiros/fees/calcular", headers=KARINE).json() == {"novos": 0}  # não repete
    [fee] = cliente.get("/api/parceiros/fees", headers=KARINE).json()
    assert (fee["regra"], fee["competencia"], fee["calculado"], fee["situacao"]) == (
        "Recorrente: 1ª parcela líquida", "2026-06-01", "12000.00", "A aprovar")
    ind = cliente.get("/api/parceiros/indicadores", headers=KARINE).json()
    assert (ind["fees"], ind["fees_quantos"]) == ("12000.00", 1)

    assert cliente.post(f"/api/parceiros/fees/{fee['id']}/aprovar", headers=KARINE, json={"valor": "10500"}).status_code == 403
    assert cliente.post(f"/api/parceiros/fees/{fee['id']}/pago", headers=SOCIO, json={"pago_em": "2026-10-20"}).status_code == 409
    aprovado = cliente.post(f"/api/parceiros/fees/{fee['id']}/aprovar", headers=SOCIO, json={"valor": "10500"}).json()
    assert (aprovado["situacao"], aprovado["valor_aprovado"], aprovado["decidido_por"]) == (
        "Aprovado, a pagar", "10500.00", "Bruno")
    pago = cliente.post(f"/api/parceiros/fees/{fee['id']}/pago", headers=SOCIO, json={"pago_em": "2026-10-20"}).json()
    assert (pago["situacao"], pago["pago_em"]) == ("Pago", "2026-10-20")
    oportunidade = fee["oportunidade_id"]
    r = cliente.post(f"/api/parceiros/indicacoes/{oportunidade}/desligar", headers=ADMIN)
    assert r.status_code == 409  # o fee guarda o vínculo


def test_acesso_e_nome_unico_e_exportacao(cliente):
    _criar(cliente)
    assert cliente.post("/api/parceiros", headers=ADMIN, json={"nome": "molina"}).status_code == 409
    assert cliente.post("/api/parceiros", headers=SOCIO, json={"nome": "Outro"}).status_code == 403
    assert cliente.get("/api/parceiros/exportar", headers=KARINE).status_code == 403
    r = cliente.get("/api/parceiros/exportar", headers=ADMIN)
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_exportacao_leva_o_cpf_ou_cnpj_logo_depois_do_nome(cliente):
    import io
    from openpyxl import load_workbook
    for nome, pessoa, doc in (("Escritório Fictício", "PJ", "11.222.333/0001-81"), ("Pessoa Fictícia", "PF", "52998224725"),
                              ("Sem Documento", "PJ", None)):
        assert cliente.post("/api/parceiros", headers=ADMIN,
                            json={"nome": nome, "tipo_pessoa": pessoa, "documento": doc}).status_code == 201
    ws = load_workbook(io.BytesIO(cliente.get("/api/parceiros/exportar", headers=ADMIN).content)).active
    linhas = list(ws.iter_rows(values_only=True))
    assert linhas[0][:3] == ("Parceiro", "CPF/CNPJ", "PF/PJ") and linhas[0][-1] == "Data do follow-up"
    assert {l[0]: l[1] for l in linhas[1:]} == {
        "Escritório Fictício": "11.222.333/0001-81", "Pessoa Fictícia": "529.982.247-25", "Sem Documento": None}
    assert ws.auto_filter.ref == f"A1:N{len(linhas)}"


# ------------------------------------------------------------------ Registrar indicação e relatório (19/10/2026)

def test_registrar_indicacao_de_empresa_nova_exige_lgpd_e_cria_a_oportunidade(cliente):
    p = _criar(cliente, "Ficus")
    base = {"empresa_nova": {"nome": "Comércio Exemplo"}, "servico": "BPO Contábil e Fiscal", "recebida_em": "2026-10-14",
            "contato_nome": "Maria", "contato_meio": "maria@exemplo.com"}
    sem = cliente.post(f"/api/parceiros/{p['id']}/indicacoes/registrar", headers=ADMIN,
                       json={**base, "autorizado_pelo_cliente": False})
    assert sem.status_code == 422 and "LGPD" in sem.json()["detail"]
    r = cliente.post(f"/api/parceiros/{p['id']}/indicacoes/registrar", headers=ADMIN,
                     json={**base, "autorizado_pelo_cliente": True})
    assert r.status_code == 201, r.text
    [i] = r.json()["indicacoes"]
    assert (i["grupo"], i["situacao"], i["recebida_em"], i["validada_em"]) == (
        "Comércio Exemplo", "Enviar proposta", "2026-10-14", None)
    [achada] = cliente.get("/api/parceiros/oportunidades", headers=ADMIN, params={"busca": "Comércio"}).json()
    assert (achada["canal"], achada["parceiro"]) == ("Ficus", "Ficus")


def test_alertas_avisam_negociacao_aberta_e_outro_parceiro(cliente, engine):
    from crm.db.modelos import Empresa
    with Session(engine) as s:
        beta = s.query(GrupoEconomico).filter_by(nome="Grupo Beta").one()
        e = Empresa(grupo_id=beta.id, razao_social="Beta Ltda")
        s.add(e)
        s.commit()
        empresa_id = e.id
    ficus, guto = _criar(cliente, "Ficus"), _criar(cliente, "Guto")
    [a] = cliente.get(f"/api/parceiros/{ficus['id']}/alertas", headers=ADMIN, params={"empresa_id": empresa_id}).json()
    assert a["tipo"] == "em_negociacao" and "Consultoria Beta" in a["texto"]
    cliente.post(f"/api/parceiros/{guto['id']}/indicacoes/registrar", headers=ADMIN, json={
        "empresa_id": empresa_id, "servico": "BPO Financeiro", "autorizado_pelo_cliente": True})
    tipos = {x["tipo"] for x in cliente.get(f"/api/parceiros/{ficus['id']}/alertas", headers=ADMIN,
                                            params={"empresa_id": empresa_id}).json()}
    assert tipos == {"em_negociacao", "outro_parceiro"}


def test_relatorio_mensal_mostra_a_etapa_e_o_fee_sem_dado_do_cliente(cliente):
    molina = _criar(cliente, contato="molina@exemplo.com", socio_responsavel="Eduardo")
    cliente.post("/api/parceiros/conferencia", headers=ADMIN, json={"texto": "Molina", "parceiro_id": molina["id"]})
    cliente.post("/api/parceiros/fees/calcular", headers=ADMIN)
    [fee] = cliente.get("/api/parceiros/fees", headers=ADMIN).json()
    cliente.post(f"/api/parceiros/fees/{fee['id']}/aprovar", headers=SOCIO, json={"valor": "10500"})
    cliente.post(f"/api/parceiros/fees/{fee['id']}/pago", headers=SOCIO, json={"pago_em": "2026-07-10"})

    rel = cliente.get(f"/api/parceiros/{molina['id']}/relatorio", headers=ADMIN, params={"mes": "2026-07"}).json()
    assert (rel["indicacoes"], rel["novas_no_mes"], rel["viraram_cliente"], rel["fee_pago_no_mes"]) == (2, 1, 1, "10500.00")
    etapas = {l["empresa"]: (l["etapa"], l["servico_contratado"]) for l in rel["linhas"]}
    assert etapas == {"Grupo Alfa": ("Cliente", "BPO Alfa"), "Grupo Beta": ("Não seguiu", None)}
    assert rel["fees"] == [{"empresa": "Grupo Alfa", "competencia": "2026-06-01", "valor": "10500.00",
                            "situacao": "Pago em 10/07/2026"}]
    texto = str(rel)
    assert "12000" not in texto and "13000" not in texto  # nenhum preço do cliente

    abril = cliente.get(f"/api/parceiros/{molina['id']}/relatorio", headers=ADMIN, params={"mes": "2026-04"}).json()
    assert abril["indicacoes"] == 1 and abril["fees"] == []
    todos = cliente.get("/api/parceiros/relatorios", headers=ADMIN, params={"mes": "2026-07"}).json()
    assert [t["parceiro"] for t in todos] == ["Molina"]
    assert cliente.get("/api/parceiros/relatorios", headers=ADMIN, params={"mes": "julho"}).status_code == 422


def test_relatorio_em_validacao_e_recusada():
    em_validacao = indicacao(indicacao_recebida_em=date(2026, 10, 16))
    linha = regras.linha_do_relatorio(em_validacao, "Grupo X", date(2026, 10, 31), HOJE)
    assert (linha.etapa, linha.proximo_passo) == ("Em validação", "Confirmação até 23/10/2026")
    vencida = indicacao(indicacao_recebida_em=date(2026, 9, 10), situacao=Situacao.EM_AVALIACAO)
    assert regras.linha_do_relatorio(vencida, "Grupo X", date(2026, 10, 31), HOJE).etapa == "Proposta enviada"
    antiga = indicacao(indicacao_recebida_em=date(2026, 9, 10))
    assert regras.linha_do_relatorio(antiga, "Grupo X", date(2026, 10, 31), HOJE).etapa == "Em conversa"
    recusada = indicacao(indicacao_recebida_em=date(2026, 10, 1), indicacao_recusada=MotivoDeIndicacaoRecusada.JA_CLIENTE)
    assert regras.linha_do_relatorio(recusada, "Grupo X", date(2026, 10, 31), HOJE).etapa == "Não aceita: já é cliente"
    conversa = indicacao(indicacao_validada_em=date(2026, 10, 2), proxima_acao_em=date(2026, 10, 28))
    linha = regras.linha_do_relatorio(conversa, "Grupo X", date(2026, 10, 31), HOJE)
    assert (linha.etapa, linha.proximo_passo) == ("Em conversa", "Próximo contato em 28/10/2026")


# ------------------------------------------------------------------ parceiro escolhido na oportunidade (19/10/2026)

def test_oportunidade_escolhe_o_parceiro_na_lista_e_liga_a_indicacao(cliente, engine):
    ficus = _criar(cliente, "Ficus", tipo="Advocacia tributária")
    nomes = cliente.get("/api/parceiros/nomes", headers=ADMIN).json()
    assert nomes == [{"id": ficus["id"], "nome": "Ficus", "tipo": "Advocacia tributária"}]

    [o] = cliente.get("/api/parceiros/oportunidades", headers=ADMIN, params={"busca": "Consultoria Beta"}).json()
    d = cliente.patch(f"/api/oportunidades/{o['id']}", headers=ADMIN,
                      json={"tipo_canal": "Parceiros", "canal": "texto qualquer", "parceiro_id": ficus["id"]}).json()
    assert (d["parceiro_id"], d["canal"], d["tipo_canal"]) == (ficus["id"], "Ficus", "Parceiros")
    [i] = cliente.get(f"/api/parceiros/{ficus['id']}", headers=ADMIN).json()["indicacoes"]
    assert (i["nome"], i["recebida_em"]) == ("Consultoria Beta", "2026-09-01")

    # Salvar o painel de novo, com o mesmo parceiro, não mexe em nada; trocar para nenhum desliga.
    assert cliente.patch(f"/api/oportunidades/{o['id']}", headers=ADMIN, json={"parceiro_id": ficus["id"]}).status_code == 200
    d = cliente.patch(f"/api/oportunidades/{o['id']}", headers=ADMIN, json={"parceiro_id": None, "tipo_canal": "Sócios"}).json()
    assert d["parceiro_id"] is None
    assert cliente.get(f"/api/parceiros/{ficus['id']}", headers=ADMIN).json()["indicacoes"] == []
    assert cliente.patch(f"/api/oportunidades/{o['id']}", headers=ADMIN, json={"parceiro_id": 999}).status_code == 404


# ------------------------------------------------------------------ follow-up de parceiros (19/10/2026)

def test_cadencia_sugerida_por_nivel():
    from crm.domain.listas import NivelDeParceiro as N
    assert regras.sugerir_proximo_follow_up(N.ESTRATEGICO, date(2026, 10, 19)) == date(2026, 11, 19)
    assert regras.sugerir_proximo_follow_up(N.ESTRUTURADO, date(2026, 11, 30)) == date(2027, 2, 28)
    assert regras.sugerir_proximo_follow_up(N.INDICADOR, date(2026, 10, 19)) == date(2027, 4, 19)


def test_registrar_follow_up_guarda_historico_e_marca_o_proximo(cliente):
    p = _criar(cliente, "Ficus", nivel="Estratégico", proximo_follow_up="Fechar a lista", proximo_follow_up_em="2026-10-15")
    assert (p["proximo_follow_up_em"], p["cadencia_meses"], p["follow_ups"]) == ("2026-10-15", 1, [])
    d = cliente.post(f"/api/parceiros/{p['id']}/follow-ups", headers=ADMIN, json={
        "feito_em": "2026-10-19", "resultado": "Pediu indicação", "nota": "Vai levantar dois clientes",
        "proximo_follow_up": "Retomar os dois nomes", "proximo_follow_up_em": "2026-11-19"}).json()
    assert (d["proximo_follow_up"], d["proximo_follow_up_em"]) == ("Retomar os dois nomes", "2026-11-19")
    [f] = d["follow_ups"]
    assert (f["resultado"], f["nota"], f["registrado_por"]) == ("Pediu indicação", "Vai levantar dois clientes", "Eduardo Luiz")
    assert d["etapa"] == "Mapeado"  # "Relação em risco" ou qualquer resultado não muda a etapa sozinho
    r = cliente.post(f"/api/parceiros/{p['id']}/follow-ups", headers=ADMIN,
                     json={"feito_em": "2026-10-20", "resultado": "Relação em risco"}).json()
    assert r["proximo_follow_up_em"] == "2026-11-19" and r["etapa"] == "Mapeado" and len(r["follow_ups"]) == 2
    assert cliente.post(f"/api/parceiros/{p['id']}/follow-ups", headers=SOCIO,
                        json={"feito_em": "2026-10-20", "resultado": "Sem novidade"}).status_code == 403


def test_indicador_sem_follow_up_e_atrasados(cliente):
    _criar(cliente, "Sem data")
    _criar(cliente, "Atrasado", proximo_follow_up="Ligar", proximo_follow_up_em="2026-10-10")
    _criar(cliente, "Em dia", proximo_follow_up="Café", proximo_follow_up_em="2026-11-10")
    ind = cliente.get("/api/parceiros/indicadores", headers=ADMIN, params={"hoje": "2026-10-19"}).json()
    assert (ind["sem_follow_up"], ind["follow_up_atrasado"]) == (1, 1)
    comp = cliente.get("/api/parceiros/indicadores/composicao", headers=ADMIN,
                       params={"indicador": "sem_follow_up", "hoje": "2026-10-19"}).json()
    assert [(c["parceiro"], c["referencia"], c["valor"]) for c in comp] == [("Sem data", "Sem data", "1"),
                                                                          ("Atrasado", "Atrasado", "9")]
    [linha] = [x for x in cliente.get("/api/parceiros", headers=ADMIN).json() if x["nome"] == "Em dia"]
    assert (linha["proximo_follow_up"], linha["proximo_follow_up_em"]) == ("Café", "2026-11-10")


def test_parceiro_com_follow_up_entra_na_agenda_so_para_quem_ve_parceiros(cliente, engine):
    with Session(engine) as s:
        agenda = Perfil(nome="Só agenda", permissoes=["agenda.ver"])
        s.add(agenda)
        s.flush()
        s.add(Usuario(email="ana@grupocriterio.com.br", perfil_id=agenda.id))
        s.commit()
    _criar(cliente, "Ficus", nivel="Estratégico", socio_responsavel="EL",
           proximo_follow_up="Fechar a lista", proximo_follow_up_em="2026-10-15")
    _criar(cliente, "Sem nada")
    itens = cliente.get("/api/agenda", headers=ADMIN, params={"hoje": "2026-10-19"}).json()["itens"]
    [p] = [i for i in itens if i["tipo"] == "parceiro"]
    assert (p["titulo"], p["balde"], p["dias_de_atraso"], p["captador"], p["subtitulo"]) == (
        "Ficus", "atrasada", 4, "EL", "Estratégico · Mapeado")
    ana = {"Authorization": "Bearer ana@grupocriterio.com.br|Ana"}
    itens = cliente.get("/api/agenda", headers=ana, params={"hoje": "2026-10-19"}).json()["itens"]
    assert [i for i in itens if i["tipo"] == "parceiro"] == []
