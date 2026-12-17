"""Listas controladas do funil comercial e a normalização da planilha de 2026.

A planilha registra estes campos em texto livre, e o mesmo conceito aparece
escrito de várias formas: "Socio" e "Sócios", "Enviar proposta" e
"Enviar Proposta". Aqui cada conceito tem um valor só, e o de-para converte o
que veio da planilha.

⚠️ As listas são **proposta**, autorizada por Eduardo em 19/09/2026 ("pode
propor"), e ainda não aprovadas. Mudar um valor é mudar este módulo e a carga.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import Enum

__all__ = [
    "AderenciaDaPromessa",
    "TemaDaExpectativa",
    "Situacao",
    "SituacaoLead",
    "MotivoDeDescarte",
    "DesfechoDaConversa",
    "MotivoDeTransbordo",
    "DestinoDoTransbordo",
    "AutorDaMensagem",
    "Tom",
    "SituacaoGrupo",
    "SituacaoEmpresa",
    "SituacaoContrato",
    "SituacaoAbordagem",
    "CanalDeAbordagem",
    "PapelContato",
    "Origem",
    "TipoDeOcorrencia",
    "TipoCanal",
    "Temperatura",
    "LinhaServico",
    "MotivoRecusa",
    "Normalizacao",
    "normalizar_situacao",
    "normalizar_tipo_canal",
    "normalizar_temperatura",
    "normalizar_linha_servico",
    "normalizar_motivo_recusa",
    "normalizar_captador",
]


def _chave(texto: str | None) -> str:
    """Reduz o texto à sua forma comparável: sem acento, sem caixa, sem sobra."""
    if texto is None:
        return ""
    sem_acento = unicodedata.normalize("NFKD", str(texto))
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


class Situacao(Enum):
    """Onde a oportunidade está no funil."""

    ENVIAR_PROPOSTA = "Enviar proposta"
    EM_AVALIACAO = "Em avaliação pela empresa"
    ON_HOLD = "On hold"
    ACEITA = "Aceita"
    PERDIDA = "Perdida"
    """Desde 10/10/2026 (decisão de Eduardo), "Recusada" e "Perdido" são uma etapa só: Perdida, com o motivo
    obrigatório (`MotivoRecusa`). A tarefa `2026_10_10_perdida_e_motivos` levou as linhas antigas."""

    @property
    def decidida(self) -> bool:
        """Situação terminal — o denominador da taxa de conversão.

        Decisão de Eduardo em 22/09/2026: a conversão conta só o que já tem
        desfecho. Oportunidade em aberto não entra — ela ainda pode fechar, e
        contá-la penalizaria o time por um resultado que não aconteceu. Ver
        `crm.domain.indicadores.TaxaDeConversao` para o cálculo.
        """
        return self in {Situacao.ACEITA, Situacao.PERDIDA}

    @property
    def ganha(self) -> bool:
        return self is Situacao.ACEITA


class SituacaoLead(Enum):
    """Onde o lead está antes de virar oportunidade.

    ⚠️ **Proposta.** O funil de lead não existe na planilha de 2026 — ela começa
    na proposta já enviada. Estes cinco estados saem do desenho aprovado em
    19/09/2026 e ainda não foram usados por ninguém.
    """

    NOVO = "Novo"
    EM_CONTATO = "Em contato"
    QUALIFICADO = "Qualificado"
    CONVERTIDO = "Convertido"
    DESCARTADO = "Descartado"

    @property
    def aberto(self) -> bool:
        return self in {SituacaoLead.NOVO, SituacaoLead.EM_CONTATO, SituacaoLead.QUALIFICADO}


class SituacaoGrupo(Enum):
    """O que o grupo econômico é para a Critério hoje.

    ``FUNDIDO`` é o estado de um grupo que se revelou parte de outro. Ele não é
    apagado: a arquitetura proíbe exclusão física. Fica apontando para quem o
    absorveu, e o histórico continua legível.
    """

    PROSPECT = "Prospect"
    CLIENTE = "Cliente"
    ENCERRADO = "Encerrado"
    FUNDIDO = "Fundido"

    @property
    def ativo(self) -> bool:
        return self in {SituacaoGrupo.PROSPECT, SituacaoGrupo.CLIENTE}


class SituacaoEmpresa(Enum):
    ATIVA = "Ativa"
    INATIVA = "Inativa"
    BAIXADA = "Baixada"


class SituacaoContrato(Enum):
    """Onde o contrato está — início do E2 (Etapa 2), 23/09/2026.

    Nasce de uma oportunidade aceita, sem assinatura automática ainda (o
    Clicksign não entrou nesta rodada — decisão de Eduardo). Por isso começa
    aguardando assinatura, não ativo: o documento existir não significa que
    foi assinado.
    """

    AGUARDANDO_ASSINATURA = "Aguardando assinatura"
    ATIVO = "Ativo"
    SUSPENSO = "Suspenso"
    ENCERRADO = "Encerrado"

    @property
    def em_vigor(self) -> bool:
        return self is SituacaoContrato.ATIVO


class SituacaoAbordagem(Enum):
    """Onde a abordagem de uma conta âncora está — agente SDR, 26/09/2026.

    Só a pessoa tira uma abordagem de "Aguardando aprovação": o agente
    prepara, nunca envia (decisão de Eduardo em 26/09/2026).
    """

    A_PREPARAR = "A preparar"
    PESQUISANDO = "Pesquisando"
    AGUARDANDO_APROVACAO = "Aguardando aprovação"
    APROVADA = "Aprovada"
    """Só no WhatsApp: aprovada, esperando a pessoa enviar pelo aplicativo.
    O e-mail vai de "Aguardando aprovação" direto para "Enviada"."""
    ENVIADA = "Enviada"
    DESCARTADA = "Descartada"
    ERRO = "Erro"
    BLOQUEADA = "Bloqueada"
    """Nunca gravada: é como a tela vê uma abordagem a preparar sem quem a
    apresente. Calculada na leitura, para não haver duas fontes da mesma regra."""


class CanalDeAbordagem(Enum):
    """Por onde a mensagem aprovada sai."""

    EMAIL = "E-mail"
    WHATSAPP = "WhatsApp"


class PapelContato(Enum):
    """Para que serve falar com esta pessoa."""

    DECISOR = "Decisor"
    INFLUENCIADOR = "Influenciador"
    USUARIO = "Usuário"
    PONTO_FOCAL = "Ponto focal"


class Origem(Enum):
    """De onde o registro veio.

    Distingue o que a carga trouxe do que nasceu no CRM. Enquanto a planilha e o
    CRM rodarem em paralelo — decisão de Eduardo em 20/09/2026 — essa diferença
    é o que permite recarregar sem atropelar o que foi digitado aqui.
    """

    CARGA_2026 = "Carga 2026"
    CRM = "CRM"
    KIT_BRUNO_2026 = "Recuperação e-mail/WhatsApp (Bruno)"
    CARTEIRA_ANTERIOR = "Carteira anterior ao CRM"
    QUESTIONARIO = "Questionário do cliente"
    """Nasceu do questionário para proposta que o próprio cliente preencheu no site (01/10/2026)."""
    """Propostas de 2026 do kit de transferência que o Bruno passou ao Eduardo
    em 22/09/2026 — reconstruídas por ele a partir do próprio e-mail e WhatsApp,
    enquanto foi o comercial exclusivo da Critério. Origem própria, não é
    'Carga 2026' (não veio da planilha) nem 'CRM' (não nasceu digitada aqui)."""


class SituacaoDoQuestionario(Enum):
    """O que o CRM fez com um questionário buscado no site (01/10/2026)."""

    IMPORTADO = "Importado"
    PRECISA_DE_VOCE = "Precisa de você"
    """Já havia oportunidade em aberto para o CNPJ: o CRM não duplica, a pessoa escolhe."""
    DESCARTADO = "Descartado"
    """A mesma empresa enviou mais de uma vez e quem resolve ficou com outro envio (11/11/2026). Fica guardado,
    não vira nada."""


class TipoDeMatriz(Enum):
    """As duas matrizes oficiais de proposta em PowerPoint (01/10/2026): BPO Contábil (contábil,
    fiscal e DP) e BPO Financeiro (três planos de preço de tabela)."""

    CONTABIL = "Contábil"
    FINANCEIRO = "Financeiro"


class TipoDeEventoDeContrato(Enum):
    """O que aconteceu com um contrato depois de assinado — Etapa 2.

    Cada evento é um fato **imutável**: corrigir um erro é registrar outro evento,
    nunca reescrever o anterior. É o que sustenta, depois, expansão, contração e
    encerramento com motivo (insumos de NRR e churn).
    """

    ADITIVO = "Aditivo"
    REAJUSTE = "Reajuste"
    EXPANSAO = "Expansão"
    CONTRACAO = "Contração"
    RENOVACAO = "Renovação"
    ENCERRAMENTO = "Encerramento"
    """Desde 10/10/2026 tem duas datas: `data_do_evento` é o **anúncio** (o cliente avisou) e `data_da_saida`
    a **saída efetiva** (30 ou 60 dias depois, pela cláusula de multa e pela transição ao novo contador). Até a
    saída o contrato segue Ativo e faturando; o MRR cai e o churn conta na saída."""
    DESISTENCIA = "Desistência da saída"
    """O cliente em aviso de saída decidiu ficar (10/10/2026): desfaz o encerramento anunciado."""
    CORRECAO = "Correção"
    """Corrige um valor **lançado errado** (por exemplo, na carga inicial). Guarda o antes e o
    depois e o motivo, mas **não é um movimento comercial**: não conta como expansão, contração
    nem reajuste no MRR do período."""


class SituacaoDaAprovacao(Enum):
    """Pedido de evento de contrato acima da alçada (02/10/2026): espera quem aprova."""

    AGUARDANDO = "Aguardando"
    APROVADO = "Aprovado"
    RECUSADO = "Recusado"


class IniciativaDoEncerramento(Enum):
    """Quem decidiu encerrar o contrato — separa saída do cliente de saída da Critério.

    Pedido de Eduardo em 26/09/2026: é o que distingue *churn* (o cliente saiu) de
    *saída organizada* (a Critério saiu). Fica **separado** da categoria do motivo: a
    categoria diz *por que*, a iniciativa diz *quem*. Os dois se combinam livremente
    ("Preço" pode ser o cliente que achou caro ou a Critério que reajustou para sair).
    """

    CLIENTE = "Cliente"
    CRITERIO = "Critério"


class MotivoDeEncerramento(Enum):
    """Por que um contrato foi encerrado — insumo da análise de saída (churn).

    **Lista aprovada por Eduardo em 10/10/2026** (antes era proposta). Nenhum documento do projeto trazia uma
    lista de motivos de saída; esta parte da lista de motivos de recusa que já existe
    (Preço, Concorrência, Internalizou, Escopo, Outro) e do conceito de "saída organizada"
    do modelo de classificação da carteira (classe C). Guardada como texto legível, não
    como tipo nativo do banco, para poder mudar com um `UPDATE` quando for aprovada.

    A lista responde *por que saiu*, não *quem decidiu*. Se a análise precisar separar saída
    por iniciativa do cliente de saída por iniciativa da Critério, isso vira um segundo campo.
    """

    PRECO = "Preço"
    INSATISFACAO = "Insatisfação com o serviço"
    CONCORRENCIA = "Migrou para concorrente"
    INTERNALIZOU = "Internalizou a operação"
    EMPRESA_ENCERROU = "Empresa encerrada, vendida ou reestruturada"
    INADIMPLENCIA = "Inadimplência"
    SAIDA_ORGANIZADA = "Saída organizada pela Critério"
    NAO_PRECISA_MAIS = "Não precisa mais do serviço"
    OUTRO = "Outro"


class OrigemDoDado(Enum):
    """De onde veio um dado da ficha de volumetria — E4.

    Guardar a origem de cada campo é o que permite, depois, dizer quanto do porte
    saiu de um número declarado no questionário e quanto de uma conversa.
    """

    ENTREVISTA = "Entrevista"
    QUESTIONARIO = "Questionário"


#: De onde vem uma mudança de preço registrada no histórico.
ORIGEM_DA_MUDANCA_NO_CRM = "CRM"
ORIGEM_DA_MUDANCA_NA_RECARGA = "Recarga da planilha"


class TipoDeOcorrencia(Enum):
    """O que uma linha do relatório de conferência pede de quem lê.

    Três tipos, pensados para a pergunta de quem confere a carga: *o que ficou
    pendente, o que foi corrigido, o que mudou?* Mais categorias que isso
    obrigariam a pessoa a decorar a taxonomia antes de conseguir conferir.
    """

    PENDENCIA = "Precisa de você"
    AJUSTE = "Ajustado sozinho"
    MUDANCA = "Mudou na recarga"


class TipoCanal(Enum):
    """Primeira camada da origem: a categoria de quem trouxe o lead."""

    SOCIOS = "Sócios"
    PARCEIROS = "Parceiros"
    ADVOGADOS = "Advogados"
    CARTEIRA = "Carteira"
    INTERNO = "Interno"
    COLABORADORES = "Colaboradores"
    TRAFEGO_PAGO = "Tráfego pago"
    AFILIADOS = "Afiliados"
    PROSPECCAO_ATIVA = "Prospecção ativa"
    """O lead frio: a Critério foi atrás dele, a partir de uma lista. Entrou em
    27/09/2026 com o SDR de IA, que qualifica tráfego pago e leads frios."""

    @property
    def em_operacao(self) -> bool:
        """Tráfego pago, afiliados e prospecção ativa ainda não operam.

        Existem na lista desde já para que o indicador de origem possa medir a
        redução da dependência de sócios a partir do primeiro lead. Os dois
        canais do SDR de IA passam a operar quando o WhatsApp estiver pronto.
        """
        return self not in {TipoCanal.TRAFEGO_PAGO, TipoCanal.AFILIADOS, TipoCanal.PROSPECCAO_ATIVA}


class MotivoDeDescarte(Enum):
    """Por que o lead ficou fora do perfil — SDR de IA, 27/09/2026.

    A lista saiu da amostra do painel aprovada por Eduardo em 27/09/2026.
    "Pediu para não ser contatado" marca o lead como "não contatar": nenhuma
    mensagem sai para ele depois disso.
    """

    PORTE_ABAIXO = "Porte abaixo do mínimo"
    SERVICO_PONTUAL = "Só quer serviço pontual"
    JA_TEM_CONTADOR = "Já tem contador e não quer trocar agora"
    NAO_CONTATAR = "Pediu para não ser contatado"
    SEGMENTO = "Segmento que a Critério não atende"
    ORCAMENTO = "Orçamento abaixo do piso"
    EXPECTATIVA = "Esperava outra coisa (a promessa não bate)"
    """Entrou em 04/10/2026 com a aderência da promessa: conta em "perdidos por expectativa"."""
    OUTRO = "Outro"


class DesfechoDaConversa(Enum):
    """Como terminou uma conversa do SDR de IA.

    Os dois primeiros são veredito da IA — é o que o painel chama de
    "qualificação concluída pela IA". Os outros dois não são.
    """

    QUALIFICADO = "Qualificado"
    FORA_DO_PERFIL = "Fora do perfil"
    TRANSBORDO = "Passou para a equipe"
    PAROU = "Parou no meio"

    @property
    def veredito_da_ia(self) -> bool:
        return self in {DesfechoDaConversa.QUALIFICADO, DesfechoDaConversa.FORA_DO_PERFIL}


class MotivoDeTransbordo(Enum):
    """Por que a IA passou a conversa para uma pessoa."""

    PEDIU_PESSOA = "Pediu para falar com uma pessoa"
    PRECO = "Perguntou o preço"
    GRUPO_COMPLEXO = "Grupo com vários CNPJs"
    DUVIDA_TECNICA = "Dúvida técnica fora do roteiro"
    LEAD_IRRITADO = "Lead irritado"
    SISTEMA_FORA = "Sistema externo fora do ar"
    # Gatilhos T8 e T9 de `sdr-ia-limites-de-atuacao.md` (fase 1 do SDR de IA, 23/10/2026).
    SERVICO_SEM_ROTEIRO = "Serviço sem roteiro"
    URGENCIA_LEGAL = "Urgência com prazo legal"
    OUTRO = "Outro"


class DestinoDoTransbordo(Enum):
    """Para quem a IA passou a conversa."""

    COMERCIAL_C1 = "Comercial · BPO (C1)"
    CONSULTORIA_C2 = "Consultoria (C2)"
    SOCIOS = "Sócios · conta grande"
    TECNICO_FISCAL = "Técnico fiscal"
    SUCESSO_DO_CLIENTE = "Sucesso do Cliente"
    """Gatilho T11: quem já é cliente vai para a equipe que cuida da empresa dele (23/10/2026)."""


class AutorDaMensagem(Enum):
    LEAD = "Lead"
    IA = "IA"
    EQUIPE = "Equipe"


class Tom(Enum):
    """Tom de uma mensagem do lead, como a IA o leu."""

    POSITIVO = "Positivo"
    NEUTRO = "Neutro"
    NEGATIVO = "Negativo"


class IndiceDeReajuste(Enum):
    """Índice de reajuste do contrato. Pedido de Karine em 30/09/2026: só
    registra o índice escolhido, sem calcular o reajuste."""

    IPCA = "IPCA (IBGE)"
    IGPM = "IGP-M (FGV)"
    SEM_REAJUSTE = "Sem reajuste"


class Temperatura(Enum):
    FRIO = "Frio"
    MORNO = "Morno"
    QUENTE = "Quente"


class LinhaServico(Enum):
    """C1 e C2, como a planilha registra.

    Regra de Eduardo em 27/09/2026: **C1 é recorrente, C2 não é recorrente**.
    A linha sai do serviço (`crm.domain.servicos`), no passado e daqui para
    frente. Antes disso, C1 era descrito como "BPO contábil, fiscal e DP" e C2
    como "consultorias em geral".
    """

    C1 = "C1"
    C2 = "C2"

    @property
    def descricao(self) -> str:
        return {LinhaServico.C1: "Recorrente", LinhaServico.C2: "Não recorrente"}[self]


class MotivoRecusa(Enum):
    """Por que a oportunidade foi perdida — **lista aprovada por Eduardo em 10/10/2026**, obrigatória ao mover para
    Perdida ("Outro" pede a descrição).

    A planilha mistura motivo com situação — "Em formalização" e "Em avaliação
    pela empresa" não são motivos de recusa, são estados. O de-para separa os
    dois e devolve um aviso.
    """

    PRECO = "Preço"
    SEM_RETORNO = "Sem retorno do cliente"
    DESISTENCIA = "Desistência"
    CLIENTE_INTERNALIZOU = "Cliente internalizou"
    CONCORRENCIA = "Concorrência"
    MOMENTO = "Momento / adiou a decisão"
    ESCOPO = "Escopo não atende"
    EXPECTATIVA = "Expectativa diferente da promessa"
    """Entrou em 04/10/2026 com a aderência da promessa: conta em "perdidos por expectativa"."""
    PRO_BONO = "Pro bono"
    OUTRO = "Outro"


@dataclass(frozen=True)
class Normalizacao[T]:
    """O resultado de converter um valor da planilha.

    `valor` é ``None`` quando o texto não corresponde a nenhum item da lista.
    `aviso` explica o que aconteceu e alimenta o relatório de conferência da
    carga — nada é descartado em silêncio.
    """

    valor: T | None
    original: str | None
    aviso: str | None = None

    @property
    def ok(self) -> bool:
        return self.valor is not None

    @property
    def ajustado(self) -> bool:
        """Converteu, mas o texto de origem não era o valor canônico."""
        return self.ok and self.aviso is not None


_SITUACAO: dict[str, Situacao] = {
    "enviar proposta": Situacao.ENVIAR_PROPOSTA,
    "em avaliacao pela empresa": Situacao.EM_AVALIACAO,
    "em avaliacao": Situacao.EM_AVALIACAO,
    "on hold": Situacao.ON_HOLD,
    "aceita": Situacao.ACEITA,
    "aceito": Situacao.ACEITA,
    "recusada": Situacao.PERDIDA,
    "recusado": Situacao.PERDIDA,
    "perdido": Situacao.PERDIDA,
    "perdida": Situacao.PERDIDA,
}

_TIPO_CANAL: dict[str, TipoCanal] = {
    "socio": TipoCanal.SOCIOS,
    "socios": TipoCanal.SOCIOS,
    "parceiro": TipoCanal.PARCEIROS,
    "parceiros": TipoCanal.PARCEIROS,
    "advogado": TipoCanal.ADVOGADOS,
    "advogados": TipoCanal.ADVOGADOS,
    "carteira": TipoCanal.CARTEIRA,
    "interno": TipoCanal.INTERNO,
    "colaborador": TipoCanal.COLABORADORES,
    "colaboradores": TipoCanal.COLABORADORES,
    "trafego pago": TipoCanal.TRAFEGO_PAGO,
    "prospeccao ativa": TipoCanal.PROSPECCAO_ATIVA,
    "afiliado": TipoCanal.AFILIADOS,
    "afiliados": TipoCanal.AFILIADOS,
}

_TEMPERATURA: dict[str, Temperatura] = {
    "frio": Temperatura.FRIO,
    "morno": Temperatura.MORNO,
    "quente": Temperatura.QUENTE,
}

_LINHA: dict[str, LinhaServico] = {"c1": LinhaServico.C1, "c2": LinhaServico.C2}

_MOTIVO: dict[str, MotivoRecusa] = {
    "preco": MotivoRecusa.PRECO,
    "sem retorno": MotivoRecusa.SEM_RETORNO,
    "sem retorno do cliente": MotivoRecusa.SEM_RETORNO,
    "momento / adiou a decisao": MotivoRecusa.MOMENTO,
    "escopo nao atende": MotivoRecusa.ESCOPO,
    "expectativa diferente": MotivoRecusa.EXPECTATIVA,
    "expectativa diferente da promessa": MotivoRecusa.EXPECTATIVA,
    "nao nos retornou": MotivoRecusa.SEM_RETORNO,
    "desistencia": MotivoRecusa.DESISTENCIA,
    "possivel desistencia": MotivoRecusa.DESISTENCIA,
    "cliente internalizou": MotivoRecusa.CLIENTE_INTERNALIZOU,
    "concorrencia": MotivoRecusa.CONCORRENCIA,
    "momento": MotivoRecusa.MOMENTO,
    "escopo": MotivoRecusa.ESCOPO,
    "pro-bono": MotivoRecusa.PRO_BONO,
    "pro bono": MotivoRecusa.PRO_BONO,
}

# Textos que a planilha registra como motivo de recusa, mas que descrevem a
# situação da oportunidade. Não viram motivo: viram aviso.
_MOTIVO_E_SITUACAO: dict[str, Situacao] = {
    "em formalizacao": Situacao.ACEITA,
    "em avaliacao pela empresa": Situacao.EM_AVALIACAO,
    "proposta reajustada": Situacao.ENVIAR_PROPOSTA,
}

# Captadores. "AN" aparece no histórico anterior a 2026 e ninguém soube dizer
# quem é; Eduardo determinou em 19/09/2026 que seja convertido para "BO".
_CAPTADOR_DEPARA: dict[str, str] = {"an": "BO"}
# "IP" = Ian Pugsley, pedido de Karine em 17/12/2026.
_CAPTADORES = {"BO", "EL", "TC", "FS", "JC", "MO", "JS", "IP"}


def _converter[T](
    bruto: str | None, tabela: dict[str, T], nome_do_campo: str
) -> Normalizacao[T]:
    chave = _chave(bruto)
    if not chave:
        return Normalizacao(None, bruto, f"{nome_do_campo} vazio")
    valor = tabela.get(chave)
    if valor is None:
        return Normalizacao(None, bruto, f"{nome_do_campo} fora da lista: {bruto!r}")
    canonico = getattr(valor, "value", valor)
    if str(bruto) != str(canonico):
        return Normalizacao(valor, bruto, f"{bruto!r} convertido para {canonico!r}")
    return Normalizacao(valor, bruto)


def normalizar_situacao(bruto: str | None) -> Normalizacao[Situacao]:
    return _converter(bruto, _SITUACAO, "situação")


def normalizar_tipo_canal(bruto: str | None) -> Normalizacao[TipoCanal]:
    return _converter(bruto, _TIPO_CANAL, "tipo de canal")


def normalizar_temperatura(bruto: str | None) -> Normalizacao[Temperatura]:
    return _converter(bruto, _TEMPERATURA, "temperatura")


def normalizar_linha_servico(bruto: str | None) -> Normalizacao[LinhaServico]:
    return _converter(bruto, _LINHA, "linha de serviço")


def normalizar_motivo_recusa(bruto: str | None) -> Normalizacao[MotivoRecusa]:
    """Converte o motivo, separando o que na verdade é situação."""
    chave = _chave(bruto)
    if not chave:
        return Normalizacao(None, bruto, "motivo de recusa vazio")
    situacao = _MOTIVO_E_SITUACAO.get(chave)
    if situacao is not None:
        return Normalizacao(
            None,
            bruto,
            f"{bruto!r} descreve situação, não motivo — "
            f"conferir se a situação é {situacao.value!r}",
        )
    return _converter(bruto, _MOTIVO, "motivo de recusa")


def normalizar_captador(bruto: str | None) -> Normalizacao[str]:
    """Converte as iniciais do responsável pela captação."""
    chave = _chave(bruto)
    if not chave:
        return Normalizacao(None, bruto, "captador vazio")
    destino = _CAPTADOR_DEPARA.get(chave)
    if destino is not None:
        return Normalizacao(
            destino, bruto, f"{bruto!r} convertido para {destino!r} por decisão de Eduardo"
        )
    sigla = chave.upper()
    if sigla not in _CAPTADORES:
        return Normalizacao(None, bruto, f"captador desconhecido: {bruto!r}")
    if str(bruto) != sigla:
        return Normalizacao(sigla, bruto, f"{bruto!r} convertido para {sigla!r}")
    return Normalizacao(sigla, bruto)


class AderenciaDaPromessa(Enum):
    """O que o lead esperava bate com o que a peça prometeu? Registrado no primeiro contato (amostra
    aprovada por Eduardo em 04/10/2026). Aderência = "Bate" ÷ respondidos; "Em parte" não conta como
    aderente e aparece separado."""

    BATE = "Bate"
    EM_PARTE = "Em parte"
    NAO_BATE = "Não bate"


class TemaDaExpectativa(Enum):
    """Sobre o quê a expectativa não bateu (pode ser mais de um). Insumo da Descoberta do Cliente."""

    PRECO = "Preço"
    ESCOPO = "Serviço / escopo"
    PRAZO = "Prazo"
    PERFIL = "Porte ou segmento"
    OUTRO = "Outro"


# --- Parceiros (19/10/2026, amostra aprovada por Eduardo) --------------------------------------------


class NivelDeParceiro(Enum):
    """Os três níveis da parceria, aprovados por Eduardo em 19/10/2026."""

    INDICADOR = "Indicador"
    """Indica de vez em quando; recebe o finder fee do contrato padrão, sem ritual."""
    ESTRUTURADO = "Estruturado"
    """Fee, perfil de cliente combinado, relatório mensal e pedido de indicação a cada trimestre."""
    ESTRATEGICO = "Estratégico"
    """Co-entrega: divisão de escopo por escrito, cliente atendido junto, evento, indicação nos dois sentidos."""


class EtapaDoParceiro(Enum):
    """O funil da relação com o parceiro. Três etapas se marcam à mão (Mapeado, Qualificado, Estratégico); as
    outras saem dos dados (`crm.domain.parceiros.etapa_do_parceiro`)."""

    MAPEADO = "Mapeado"
    QUALIFICADO = "Qualificado"
    FORMALIZADO = "Formalizado"
    ATIVADO = "Ativado"
    PRODUTIVO = "Produtivo"
    ESTRATEGICO = "Estratégico"
    DORMENTE = "Dormente"

    @property
    def manual(self) -> bool:
        return self in {EtapaDoParceiro.MAPEADO, EtapaDoParceiro.QUALIFICADO, EtapaDoParceiro.ESTRATEGICO}


class AcordoDoParceiro(Enum):
    """Em que pé está o combinado com o parceiro. "Informal, com fee" é a fila da regularização: Eduardo confirmou
    em 19/10/2026 que já há fee prometido fora de contrato."""

    CONTRATO_ASSINADO = "Contrato assinado"
    CONTRATO_EM_MINUTA = "Contrato em minuta"
    INFORMAL_COM_FEE = "Informal, com fee"
    SEM_ACORDO = "Sem acordo"


class TipoDePessoa(Enum):
    """O parceiro pessoa física assina o mesmo contrato da PJ, só com a qualificação de PF (19/10/2026)."""

    PJ = "PJ"
    PF = "PF"


class RegraDoFee(Enum):
    """Como o fee se calcula (cláusula 3 do contrato padrão de finder fee)."""

    PRIMEIRA_PARCELA = "Recorrente: 1ª parcela líquida"
    DEZ_POR_CENTO = "Não recorrente: 10% do recebido"


class SituacaoDoFee(Enum):
    """Quem aprova e paga o fee é o sócio da conta, não o financeiro (19/10/2026)."""

    A_APROVAR = "A aprovar"
    APROVADO = "Aprovado, a pagar"
    PAGO = "Pago"
    RECUSADO = "Recusado"


class MotivoDeIndicacaoRecusada(Enum):
    """Cláusula 2.2: não há fee quando a conta já está em negociação, já é cliente ou já veio de outro."""

    JA_CLIENTE = "Já é cliente"
    EM_NEGOCIACAO = "Já estava em negociação"
    OUTRO_PARCEIRO = "Já apresentada por outro parceiro"
    FORA_DO_PERFIL = "Fora do perfil"


class ResultadoDoFollowUp(Enum):
    """O que saiu do follow-up com o parceiro (19/10/2026). "Relação em risco" é só sinal: não muda a etapa sozinho."""

    PEDIU_INDICACAO = "Pediu indicação"
    RECEBEU_INDICACAO = "Recebeu indicação"
    SEM_NOVIDADE = "Sem novidade"
    RELACAO_EM_RISCO = "Relação em risco"
