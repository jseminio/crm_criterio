/** O contrato da API, espelhado em TypeScript.
 *
 * As listas controladas NÃO são declaradas aqui como união fechada: elas vêm
 * de `/api/listas`, porque `crm.domain.listas` é a única fonte. Fixá-las no
 * React criaria a segunda cópia da mesma regra — e ela envelheceria calada.
 */

export type Situacao = string;
export type Temperatura = string;
export type TipoCanal = string;

export interface Pagina<T> {
  total: number;
  itens: T[];
}

export interface GrupoResumo {
  id: number;
  nome: string;
  situacao: string;
  origem: string;
  responsavel_cs: string | null;
  observacao: string | null;
  data_entrada: string | null;
  fundido_em_id: number | null;
  quantas_oportunidades: number;
}

/** Uma parcela do não recorrente (28/10/2026): vencimento e valor, que podem ser diferentes entre si. */
export interface ParcelaDoServico {
  vencimento: string;
  valor: string;
}

export interface OportunidadeResumo {
  id: number;
  nome: string;
  grupo_id: number;
  grupo_nome: string | null;
  /** A empresa (CNPJ) da oportunidade; o grupo vem dela (01/10/2026). */
  empresa_id?: number | null;
  empresa_razao_social?: string | null;
  empresa_cnpj?: string | null;
  situacao: Situacao;
  temperatura: Temperatura | null;
  servico: string | null;
  tipo_servico: string | null;
  captador: string | null;
  tipo_canal: TipoCanal | null;
  data_colocacao: string | null;
  /** Quando a proposta foi enviada (10/10/2026). */
  data_envio_proposta?: string | null;
  preco_mensal: string | null;
  preco_anual: string | null;
  /** Só em serviço recorrente: o anual é mensal × parcelas. */
  quantidade_parcelas?: number | null;
  reajuste?: string | null;
  proxima_acao: string | null;
  proxima_acao_em: string | null;
}

export interface SugestaoDePorte {
  calculavel: boolean;
  pontuacao: string | null;
  porte: string | null;
  horas_base: number | null;
  direcionadores_aplicados: number;
}

/** Uma mudança de preço: antes, depois, quando e por quê. Só cresce. */
export interface MudancaDePreco {
  id: number;
  registrado_em: string;
  origem: string;
  motivo: string | null;
  preco_mensal_anterior: string | null;
  preco_mensal_novo: string | null;
  preco_anual_anterior: string | null;
  preco_anual_novo: string | null;
}

/** O que a exclusão leva junto (04/10/2026). `recusa` preenchida: não pode sair. */
export interface ExclusaoDaOportunidade {
  recusa: string | null;
  propostas: number;
  pendencias: number;
  precos: number;
  questionarios: number;
  leads: number;
  vendas_da_reuniao: number;
  sai_da_conversao: boolean;
}

/** O que a exclusão do contrato leva junto (30/10/2026). Anexos e envelopes ficam, sem apontar para ele. */
/** O que a exclusão do parceiro leva junto (01/12/2026). Indicações ficam, sem apontar para ele; com fee, não exclui. */
export interface ExclusaoDoParceiro {
  follow_ups: number;
  indicacoes: number;
  fees: number;
}

export interface ExclusaoDoContrato {
  eventos: number;
  pedidos_de_aprovacao: number;
  documentos_gerados: number;
  anexos: number;
  envelopes: number;
}

export interface OportunidadeDetalhe extends OportunidadeResumo {
  /** Já virou contrato: a empresa não troca mais pelo detalhe. */
  tem_contrato?: boolean;
  /** Quando a Critério assume os serviços (28/10/2026): a 13ª conta os avos a partir dela. */
  data_competencia?: string | null;
  /** O vencimento da 1ª parcela (28/10/2026): o MRR conta a partir dele. */
  data_inicio_pagamento?: string | null;
  /** Só no não recorrente: as parcelas, em ordem de vencimento (28/10/2026). */
  parcelas?: ParcelaDoServico[] | null;
  canal: string | null;
  /** O parceiro do Funil de Parceiros que indicou (19/10/2026). */
  parceiro_id?: number | null;
  linha_servico: string | null;
  servico_descricao?: string | null;
  servico_tema?: string | null;
  data_aceite: string | null;
  motivo_recusa: string | null;
  /** Obrigatória quando o motivo da perda é "Outro" (10/10/2026). */
  motivo_recusa_detalhe?: string | null;
  motivo_recusa_original: string | null;
  valor_mensalizado: string | null;
  observacao: string | null;
  origem: string;
  linha_planilha: number | null;
  /** {campo: "Entrevista" | "Questionário"}, só de campo preenchido. */
  origem_da_volumetria: Record<string, string>;
  historico_de_preco: MudancaDePreco[];
  /** Quantas reuniões com o lead (Granola) estão guardadas: a contagem da aba Granola. */
  reunioes_com_o_lead?: number;

  complexidade: number | null;
  risco_tecnico: number | null;

  documentos_fiscais_mes: number | null;
  lancamentos_contabeis_mes: number | null;
  pagamentos_mes: number | null;
  contas_bancarias: number | null;
  conciliacoes_cartao_mes: number | null;
  empregados_clt: number | null;
  admissoes_desligamentos_mes: number | null;
  cnpjs_no_escopo: number | null;
  tomadores_de_servico: number | null;
  servicos_contratados_alem_do_primeiro: number;
  tem_consolidacao_de_grupo: boolean;
  e_auditada: boolean;

  porte: string | null;
  porte_definido_por: string | null;
  porte_definido_em: string | null;
  sugestao_de_porte: SugestaoDePorte | null;
}

export interface ColunaDoFunil {
  situacao: Situacao;
  quantas: number;
  valor_mensal: string;
  valor_anual: string;
  /** Recorrentes (C1): parcela × 13 ÷ 12, com a 13ª (13/10/2026). */
  mensal_recorrente?: string;
  /** Consultoria e legalização (C2): valor único, fora do mensal. */
  pontual?: string;
  recorrentes_sem_parcela?: number;
  oportunidades: OportunidadeResumo[];
}

export interface LeadResumo {
  id: number;
  nome: string;
  empresa_texto: string | null;
  email: string | null;
  telefone: string | null;
  situacao: string;
  temperatura: Temperatura | null;
  tipo_canal: TipoCanal | null;
  canal: string | null;
  captador: string | null;
  interesse: string | null;
  interesse_descricao?: string | null;
  interesse_tema?: string | null;
  campanha: string | null;
  campanha_midia: string | null;
  proxima_acao: string | null;
  proxima_acao_em: string | null;
  observacao: string | null;
  convertido_em_id: number | null;
  cnpj?: string | null;
  porte_estimado?: string | null;
  qualificado_em?: string | null;
  descartado_em?: string | null;
  motivo_descarte?: string | null;
  reuniao_marcada_para?: string | null;
  nao_contatar?: boolean;
  criado_em?: string | null;
  /** Primeiro contato e aderência da promessa (04/10/2026). */
  primeiro_contato_em?: string | null;
  /** A primeira mensagem do SDR: a tela sugere esta data enquanto o primeiro contato não foi gravado. */
  primeiro_contato_pelo_sdr?: string | null;
  aderencia?: string | null;
  aderencia_sobre?: string[] | null;
  aderencia_esperava?: string | null;
}

export interface Listas {
  situacoes: string[];
  situacoes_de_lead: string[];
  temperaturas: string[];
  /** Índices de reajuste do contrato (IPCA, IGP-M, Sem reajuste). */
  indices_de_reajuste?: string[];
  tipos_de_canal: string[];
  tipos_de_canal_em_operacao: string[];
  motivos_de_recusa: string[];
  motivos_de_encerramento: string[];
  iniciativas_de_encerramento: string[];
  papeis_de_contato: string[];
  linhas_de_servico: string[];
  situacoes_de_grupo: string[];
  captadores: string[];
  portes: string[];
  servicos: string[];
  motivos_de_descarte?: string[];
  aderencias?: string[];
  temas_de_expectativa?: string[];
}

export interface Recorte {
  quantas: number;
  valor_mensal: string;
  valor_anual: string;
  sem_preco_mensal: number;
  com_preco_mensal: number;
}

/** Originação → aceite — decisão de Eduardo em 23/09/2026.
 *
 * Só entra aceita com as duas datas; `aceitas_sem_as_duas_datas` diz quantas
 * ficaram de fora, para a tela não fingir que a amostra é o total.
 */
export interface CicloMedioDeVendas {
  dias: string | null;
  amostra: number;
  aceitas_sem_as_duas_datas: number;
  /** Originação → envio da proposta e envio → aceite (10/10/2026). */
  dias_ate_o_envio?: string | null;
  amostra_ate_o_envio?: number;
  dias_do_envio_ao_aceite?: string | null;
  amostra_do_envio_ao_aceite?: number;
  calculavel: boolean;
}

/** "Aumentar os pontos de contato" virando número — documento-de-negocio.md, seção 12.5. */
export interface Cobertura {
  em_aberto_com_proxima_acao: number;
  em_aberto_total: number;
  com_volumetria_completa: number;
  total: number;
  percentual_com_proxima_acao: string | null;
  percentual_com_volumetria_completa: string | null;
}

export interface DependenciaDeCanal {
  da_rede_de_socios: number;
  total: number;
  percentual: string | null;
}

/** Aceitas ÷ decididas — decisão de Eduardo em 22/09/2026.
 *
 * Em aberto não entra no denominador: ainda pode fechar. `abaixo_do_alerta` e
 * `atingiu_a_meta` vêm `null` só quando não há decidida nenhuma — não
 * calculável é diferente de "abaixo do alerta".
 */
export interface TaxaDeConversao {
  aceitas: number;
  decididas: number;
  percentual: string | null;
  calculavel: boolean;
  abaixo_do_alerta: boolean | null;
  atingiu_a_meta: boolean | null;
  /** Em %, de Configurações › Metas. */
  meta?: string;
  alerta?: string;
}

export interface MetaDeIndicador {
  meta: string;
  alerta: string;
  alterado_por: string | null;
  alterado_em: string | null;
}

/** Configurações › Metas (02/10/2026): MRR em reais por mês, conversão em %. */
export interface Metas {
  mrr: MetaDeIndicador;
  conversao: MetaDeIndicador;
}

/** Ticket das propostas aceitas com preço mensal > 0, com a mediana ao lado.
 * Não é o ticket médio da carteira (R$ 7.407,78, decisão de 23/09/2026). */
export interface TicketRecorrente {
  quantas: number;
  clientes: number;
  valor_mensal: string;
  ticket_medio: string | null;
  mediana: string | null;
  maior_valor: string | null;
  participacao_do_maior: string | null;
  calculavel: boolean;
}

export interface Indicadores {
  em_aberto: Recorte;
  aceitas: Recorte;
  aceitas_com_data_de_aceite: number;
  ciclo_medio: CicloMedioDeVendas;
  taxa_de_conversao: TaxaDeConversao;
  cobertura: Cobertura;
  dependencia_de_canal: DependenciaDeCanal;
  ticket_recorrente: TicketRecorrente;
  /** Perdidas por motivo (10/10/2026), do mais frequente ao menos; "Sem motivo informado" por último. */
  motivos_de_perda?: [string, number][];
  /** Originação → envio da proposta (11/10/2026), fora a planilha de 2026. */
  prazo_ate_o_envio?: { dias: string | null; mediana: string | null; amostra: number; sem_data_de_envio: number; calculavel: boolean } | null;
}

export interface Execucao {
  id: number;
  executada_em: string;
  arquivo: string;
  lidas: number;
  de_outro_ano: number;
  residuais: number;
  importadas: number;
  criadas: number;
  atualizadas: number;
  inalteradas: number;
  gravadas: number;
  ignoradas_incompletas: number;
  ignoradas_duplicatas: number;
  grupos_criados: number;
  grupos_reaproveitados: number;
  pendencias: number;
  ajustes: number;
  mudancas: number;
}

export interface ResumoPorCampo {
  tipo: string;
  campo: string | null;
  quantas: number;
}

export interface ExecucaoDetalhe extends Execucao {
  por_campo: ResumoPorCampo[];
}

export interface ContratoResumo {
  id: number;
  grupo_id: number;
  grupo_nome: string | null;
  oportunidade_id: number | null;
  empresa_id: number | null;
  /** Da carteira que já existia antes do CRM: sem data de assinatura conhecida. */
  anterior_ao_crm: boolean;
  escopo: string | null;
  preco_mensal: string | null;
  preco_anual: string | null;
  /** Se o preço já inclui o imposto (02/10/2026). Null = não informado. */
  base_do_valor: "bruto" | "liquido" | null;
  /** 13 por padrão; 12 no formato antigo, sem 13ª (11/10/2026). */
  parcelas_no_ano?: number;
  /** Recorrente ou não (13/10/2026); vazio só em contrato antigo sem serviço nem preço. */
  recorrente?: boolean | null;
  /** Quando a Critério assume os serviços (28/10/2026): a 13ª conta os avos a partir dela. */
  data_competencia?: string | null;
  /** O vencimento da 1ª parcela (28/10/2026): o MRR conta a partir dele. */
  data_inicio_pagamento?: string | null;
  /** Só no não recorrente: as parcelas, em ordem de vencimento (28/10/2026). */
  parcelas?: ParcelaDoServico[] | null;
  data_inicio: string | null;
  data_fim: string | null;
  situacao: string;
  signatario: string | null;
  /** Saída efetiva anunciada (10/10/2026): Ativo com esta data = em aviso de saída. */
  saida_em?: string | null;
  /** Razão social e nome fantasia do CNPJ, para a pesquisa (13/10/2026). */
  empresa_nome?: string | null;
  empresa_cnpj?: string | null;
}

/** Um fato do contrato depois de assinado, com o antes e o depois. Só cresce. */
export interface EventoDeContrato {
  id: number;
  tipo: "Aditivo" | "Reajuste" | "Expansão" | "Contração" | "Renovação" | "Encerramento" | "Desistência da saída" | "Correção";
  data_do_evento: string;
  registrado_em: string;
  descricao: string | null;
  /** Só no Encerramento. */
  motivo_categoria: string | null;
  /** Quem decidiu encerrar: "Cliente" ou "Critério". Só no Encerramento. */
  iniciativa: string | null;
  preco_mensal_anterior: string | null;
  preco_mensal_novo: string | null;
  preco_anual_anterior: string | null;
  preco_anual_novo: string | null;
  escopo_anterior: string | null;
  escopo_novo: string | null;
  data_fim_anterior: string | null;
  data_fim_nova: string | null;
  /** Só no Encerramento: a saída efetiva; `data_do_evento` é o anúncio. */
  data_da_saida?: string | null;
}

export interface ContratoDetalhe extends ContratoResumo {
  documento_assinado: string | null;
  observacao: string | null;
  /** Lidos do PDF assinado e conferidos (18/10/2026). Só registro. */
  multa_rescisoria?: string | null;
  aviso_previo_dias?: number | null;
  renovacao?: string | null;
  /** Mais recente primeiro. */
  eventos: EventoDeContrato[];
  /** Evento acima da alçada esperando quem aprova (02/10/2026): o contrato não recebe outro até a decisão. */
  aprovacao_pendente?: Aprovacao | null;
}

export interface Aprovacao {
  id: number;
  contrato_id: number;
  grupo_nome: string | null;
  tipo: EventoDeContrato["tipo"];
  data_do_evento: string;
  descricao: string | null;
  preco_mensal_anterior: string | null;
  preco_mensal_novo: string | null;
  preco_anual_anterior: string | null;
  preco_anual_novo: string | null;
  escopo_anterior: string | null;
  escopo_novo: string | null;
  /** Por que pediu aprovação ("redução de 18,8% no preço mensal"). */
  motivo: string;
  pedido_por: string;
  pedido_em: string;
  situacao: "Aguardando" | "Aprovado" | "Recusado";
  decidido_por: string | null;
  decidido_em: string | null;
  motivo_da_recusa: string | null;
}

export interface Ocorrencia {
  id: number;
  tipo: string;
  linha: number | null;
  campo: string | null;
  texto: string;
  /** A oportunidade desta linha, só na rodada mais recente (a linha pode mudar entre cargas). */
  oportunidade_id?: number | null;
  oportunidade_nome?: string | null;
  grupo_nome?: string | null;
  /** Como está no CRM agora, não como veio da planilha. */
  data_aceite?: string | null;
}

/** Agente SDR (26/09/2026): a fila de abordagens das contas âncora. */
export interface AbordagemResumo {
  id: number;
  grupo_id: number;
  grupo_nome: string;
  mes: string;
  quem_apresenta: string | null;
  canal: "E-mail" | "WhatsApp";
  situacao: string;
  proximo_passo: string;
  atualizado_em: string;
}

export interface Conferencia {
  regra: string;
  ok: boolean;
  texto: string;
}

export interface FichaDaConta {
  historico: string;
  pesquisa: { fato: string; fonte: string }[];
  quem_decide: string | null;
  modelo: string;
  criado_em: string;
}

export interface AbordagemDetalhe extends AbordagemResumo {
  contexto: string | null;
  destinatario: string | null;
  assunto: string | null;
  mensagem: string | null;
  versao: number;
  erro: string | null;
  ficha: FichaDaConta | null;
  conferencias: Conferencia[];
  pode_aprovar: boolean;
  aprovada_por: string | null;
  aprovada_em: string | null;
  enviada_em: string | null;
  diagnostico_agendado_em: string | null;
  link_whatsapp: string | null;
}

export interface ResumoDasAbordagens {
  mes: string;
  na_fila: number;
  abordadas: number;
  diagnosticos: number;
  aguardando_aprovacao: number;
  custo_usd: string | null;
  custo_parcial: boolean;
  /** As contas do mês que compõem os números (10/10/2026), sem as descartadas. */
  itens?: { abordagem_id: number; conta: string; situacao: string; diagnostico_agendado_em: string | null; custo_usd: string | null }[];
}

/** Um bloco de grupos que parecem ser o mesmo cliente. Só sugestão: quem funde é uma pessoa. */
export interface SugestaoDeFusao {
  confianca: "alta" | "média";
  motivo: string;
  principal_id: number;
  grupos: GrupoResumo[];
}

export type DimensaoDeRecorte = "servico" | "tipo_canal" | "captador";

/** Um corte do funil por serviço, canal ou captador. */
export interface LinhaDeRecorte {
  chave: string;
  propostas: number;
  em_aberto: number;
  aceitas: number;
  decididas: number;
  conversao: string | null;
  recorrentes: number;
  valor_mensal: string;
  ticket_medio: string | null;
  mediana: string | null;
}

export type BaldeDaAgenda = "atrasada" | "hoje" | "proximos_7_dias" | "depois" | "sem_data" | "sem_acao";

export interface ItemDaAgenda {
  tipo: "oportunidade" | "lead" | "contrato" | "pendencia" | "parceiro";
  id: number;
  titulo: string;
  subtitulo: string | null;
  situacao: string;
  temperatura: string | null;
  captador: string | null;
  valor_anual: string | null;
  proxima_acao: string | null;
  proxima_acao_em: string | null;
  balde: BaldeDaAgenda;
  dias_de_atraso: number;
  dias_desde_o_envio: number | null;
  /** Na pendência da proposta, a oportunidade a abrir (o `id` é o da pendência). */
  oportunidade_id?: number | null;
}

/** A fila de follow-up. `contagens` traz todos os baldes, mesmo os vazios. */
export interface Agenda {
  hoje: string;
  contagens: Record<BaldeDaAgenda, number>;
  itens: ItemDaAgenda[];
}

export interface MrrAtual {
  valor: string;
  contratos: number;
  suspenso_valor: string;
  suspenso_contratos: number;
  sem_preco_mensal: number;
  grupos: number;
  /** Receita mensal média por grupo (decisão de 23/09/2026). */
  ticket_por_grupo: string | null;
  mediana_por_grupo: string | null;
}

export interface MovimentoDeMrr {
  de: string;
  ate: string;
  mrr_inicio: string;
  novo: string;
  expansao: string;
  reajuste: string;
  contracao: string;
  churn_cliente: string;
  churn_criterio: string;
  churn: string;
  mrr_fim: string;
  variacao: string;
  nrr: string | null;
  grr: string | null;
}

/** MRR dos contratos registrados no CRM. Parcial: a carteira anterior não está aqui. */
export interface Mrr {
  atual: MrrAtual;
  movimento: MovimentoDeMrr;
  contratos_registrados: number;
  contratos_da_carteira_anterior: number;
  cobertura_completa: boolean;
  aviso: string;
  /** KPI oficial em 13 parcelas: meta R$ 433.333,33, alerta abaixo de R$ 216.666,67 (Configurações › Metas). */
  meta: string;
  alerta: string;
  /** Só com a carteira inteira no CRM; com o MRR parcial, null (não se compara). */
  contra_a_meta: "abaixo_do_alerta" | "entre" | "na_meta" | null;
  falta_para_a_meta: string | null;
  /** O MRR soma em bruto: os líquidos entram com este imposto (Parâmetros de cálculo). */
  imposto: string;
  contratos_liquidos: number;
  /** Sem bruto/líquido informado: somados como estão. */
  contratos_sem_base: number;
}

export type SituacaoDoRecebido = "Em dia" | "Parcial" | "Em aberto" | "Sem registro";

/** Um contrato na composição do MRR da carteira (10/10/2026). */
export interface ContratoDaCarteira {
  id: number;
  escopo: string | null;
  empresa: string | null;
  parte: "somado" | "suspenso" | "sem_preco" | "encerrado";
  mrr: string | null;
  /** A parcela em bruto que o caixa espera na competência (sem o 13 ÷ 12), com a 13ª quando cabe. */
  esperado: string;
  saida_em?: string | null;
}

export interface GrupoDaCarteira {
  grupo_id: number;
  grupo: string;
  contratos: number;
  mrr: string;
  esperado: string;
  recebido: string;
  /** null: recebeu sem ter parcela esperada na competência (fora da conta). */
  situacao: SituacaoDoRecebido | null;
  itens: ContratoDaCarteira[];
}

/** MRR da carteira por cliente: contratado × recebido na competência (10/10/2026). */
export interface MrrDaCarteira {
  competencia: string;
  mrr: string;
  contratos: number;
  grupos: number;
  suspenso: string;
  sem_preco_mensal: number;
  /** MRR em aviso de saída: ainda soma, sai na data anunciada (10/10/2026). */
  em_aviso: string;
  em_aviso_contratos: number;
  meta: string;
  alerta: string;
  esperado: string;
  recebido: string;
  recebido_fora: string;
  mes_importado: boolean;
  importado_em: string | null;
  importado_por: string | null;
  grupos_registrados: number;
  itens: GrupoDaCarteira[];
}

export type CategoriaDoMovimento = "novo" | "expansao" | "reajuste" | "contracao" | "churn_cliente" | "churn_criterio";

export interface ItemDoMovimento {
  categoria: CategoriaDoMovimento;
  grupo_id: number;
  grupo: string;
  contrato_id: number;
  escopo: string | null;
  valor: string;
  data: string | null;
  /** No churn: o motivo do encerramento e quem decidiu. */
  motivo?: string | null;
  iniciativa?: string | null;
}

export interface PreviaDeRecebimentos {
  arquivo: string;
  reconhecidas: number;
  total: string;
  meses: { competencia: string; linhas: number; total: string; substitui: string | null }[];
  problemas: { linha: number; motivo: string; trecho: string }[];
  /** Títulos com recebido zero (em aberto ou a vencer): não entram; o cliente fica Em aberto no mês. */
  sem_recebimento?: number;
}

export interface ImportacaoDeRecebimentos {
  id: number;
  arquivo: string;
  importado_por: string | null;
  importado_em: string;
  competencias: string[];
  linhas: number;
  total: string;
  fora: number;
}

export type TipoDeContato = "cliente" | "prospect";

/** Uma empresa em que a pessoa está — a pessoa pode estar em várias (30/09/2026). */
/** Uma empresa da base, para escolher a da oportunidade (01/10/2026). */
export interface EmpresaEncontrada {
  id: number;
  razao_social: string;
  nome_fantasia: string | null;
  cnpj: string | null;
  grupo_id: number;
  grupo_nome: string;
  tipo: TipoDeContato;
}

export interface EmpresaDaPessoa {
  empresa_id: number;
  razao_social: string;
  grupo_id: number;
  grupo_nome: string;
  principal: boolean;
}

export interface PessoaDeContato {
  id: number;
  nome: string;
  cargo: string | null;
  email: string | null;
  telefone: string | null;
  papel: string | null;
  observacao: string | null;
  nao_contatar: boolean;
  empresa_id: number | null;
  /** Grupo da empresa desta linha — informação; o contato é ligado só a empresas (01/10/2026). */
  grupo_id: number | null;
  /** Contato principal desta empresa. Uma empresa pode ter vários. */
  principal?: boolean;
  /** Todas as empresas em que a pessoa está. */
  empresas?: EmpresaDaPessoa[];
}

export interface EnderecoDeContato {
  logradouro: string | null;
  numero: string | null;
  complemento: string | null;
  bairro: string | null;
  municipio: string | null;
  uf: string | null;
  cep: string | null;
}

/** Cliente: uma empresa (CNPJ). Prospect: o grupo, ou a empresa quando já existe. */
export interface EntidadeDeContato {
  tipo: TipoDeContato;
  grupo_id: number;
  grupo_nome: string;
  empresa_id: number | null;
  razao_social: string | null;
  nome_fantasia: string | null;
  cnpj: string | null;
  regime_tributario?: string | null;
  endereco: EnderecoDeContato;
  /** Só cliente. */
  mensalidade: string | null;
  /** Cliente com contrato recorrente em vigor. Sem ele, é cliente **não recorrente** (consultoria pontual). */
  recorrente: boolean;
  /** Só prospect. */
  propostas: number;
  /** A empresa tem contrato (em qualquer situação): não pode ser excluída. */
  tem_contrato?: boolean;
  contatos: PessoaDeContato[];
  /** Dos sete itens (contato, e-mail, telefone, logradouro, município, UF, CEP), o que falta. */
  lacunas: string[];
}

export interface PessoaComOrigem extends PessoaDeContato {
  tipo: TipoDeContato;
  /** Nulo quando a pessoa ainda não está em empresa nem grupo. */
  grupo_nome: string | null;
  razao_social: string | null;
}

export interface PaginaDeContatos<T> {
  total: number;
  itens: T[];
}

/** Uma fusão de grupos que foi feita, com o que ela moveu, para poder ser desfeita. */
export interface FusaoFeita {
  id: number;
  principal_id: number;
  principal_nome: string;
  absorvido_id: number;
  absorvido_nome: string;
  feita_em: string;
  desfeita_em: string | null;
  /** Registro refeito a partir de um backup: a fusão é anterior ao registro. */
  reconstruida: boolean;
  empresas: number;
  oportunidades: number;
  contatos: number;
  contratos: number;
  pode_desfazer: boolean;
}

export interface EmpresaDoGrupo {
  id: number;
  razao_social: string;
  cnpj: string | null;
  mensalidade: string | null;
}

export interface NotasDoGrupo {
  receita: string;
  rentabilidade: string;
  /** A nota tal como veio da planilha/deck de classificação (revisão 1), sem o recálculo do
   * defeito 7.2 — pode diferir de `rentabilidade` acima, que é a que entra no Score. */
  rentabilidade_planilha: string;
  complexidade: string;
  disciplina: string;
  risco: string;
  cross_sell: string;
  adimplencia: string;
  semaforo: number;
  churn: number | null;
  rentabilidade_da_planilha: boolean;
  atribuido_por: string | null;
  motivo: string | null;
  registrado_em: string;
}

export interface ItemDaCarteira {
  grupo_id: number;
  grupo_nome: string;
  receita_mensal: string;
  score: string;
  classe: string;
  classe_efetiva: string;
  alerta_de_churn: string | null;
  em_cobranca: boolean;
  eixo_de_acao: string;
  semaforo: number;
  churn: number | null;
  sem_contrato_ativo: boolean;
  empresas: EmpresaDoGrupo[];
  notas: NotasDoGrupo;
  porte: PorteDoGrupo;
  /** Respostas da avaliação mais recente que as gravou (pode ser anterior à leitura mostrada). */
  avaliacao?: AvaliacaoGravada | null;
  /** Rascunho do período aberto, se houver. */
  rascunho?: RascunhoDaAvaliacao | null;
  /** Margem e honorário calculado no nível do grupo; `null` sem porte confirmado. */
  rentabilidade_do_grupo?: RentabilidadeDoGrupo | null;
  /** Soma das mensalidades dos contratos ativos e suspensos; `null` = sem contrato no CRM (vale a planilha). */
  receita_em_contrato?: string | null;
  contratos?: number;
}

/** Com contrato valendo e sem nenhuma leitura: entra no período com 7 abas (30/09/2026). */
export interface ClienteNovo {
  grupo_id: number;
  grupo_nome: string;
  desde: string | null;
  receita_em_contrato: string;
  contratos: number;
  empresas: EmpresaDoGrupo[];
  porte: PorteDoGrupo;
  rascunho?: RascunhoDaAvaliacao | null;
  rentabilidade_do_grupo?: RentabilidadeDoGrupo | null;
}

export type AbaDaAvaliacao = "complexidade" | "risco" | "disciplina" | "cross_sell" | "inadimplencia" | "porte" | "saude";

export interface RespostasDeSaude {
  semaforo: number;
  churn: number;
}

export interface RespostasDePorte extends VolumetriaEntrada {
  porte: string;
  justificativa?: string | null;
}

/** Cada aba presente foi revista por alguém neste período. */
export interface RespostasDoRascunho {
  complexidade?: string[];
  risco?: string[];
  cross_sell?: string[];
  disciplina?: RespostasDaAvaliacao["disciplina"];
  inadimplencia?: RespostasDaAvaliacao["inadimplencia"];
  porte?: RespostasDePorte;
  /** Só cliente novo. */
  saude?: RespostasDeSaude;
}

export interface RascunhoDaAvaliacao {
  respostas: RespostasDoRascunho;
  preenchidas: AbaDaAvaliacao[];
  atualizado_em: string;
  atualizado_por: string;
}

export interface RentabilidadeDoGrupo {
  porte: string;
  horas: string;
  custo_de_servir: string;
  honorario_praticado: string;
  margem: string | null;
  honorario_calculado: string;
  defasagem: string | null;
  revisao_de_honorarios: boolean;
}

export interface PeriodoDeAvaliacao {
  id: number;
  mes_de_referencia: string;
  aberto_em: string;
  aberto_por: string;
  margem_minima: string;
  margem_alvo: string;
  calculado_em: string | null;
  calculado_por: string | null;
  grupos: number;
  completos: number;
  abas: number;
  pendentes: { grupo_id: number; grupo_nome: string; preenchidas: number; abas: number; novo: boolean }[];
}

export interface JanelaDeRentabilidade {
  margem_minima: string;
  margem_alvo: string;
  origem: string;
}

export interface SimulacaoDoCliente {
  pendentes: AbaDaAvaliacao[];
  /** `null` para cliente novo, que não tem leitura anterior. */
  notas_antes: Record<string, string> | null;
  /** Cliente novo: `null` na nota cuja aba ainda falta. */
  notas_depois: Record<string, string | null>;
  score_antes: string | null;
  score_depois: string | null;
  classe_antes: string | null;
  classe_depois: string | null;
  rentabilidade: RentabilidadeDoGrupo | null;
  novo?: boolean;
}

export interface RespostasDaAvaliacao {
  complexidade: string[];
  risco: string[];
  cross_sell: string[];
  disciplina: { meses_no_prazo: number; cobranca_dobrada: boolean; atraso_recorrente: boolean };
  inadimplencia: { meses_em_dia: number; em_negociacao: boolean; ja_suspenso: boolean };
}

export interface AvaliacaoGravada {
  respostas: RespostasDaAvaliacao;
  registrado_em: string;
  atribuido_por: string | null;
}

export interface IscDaCarteira {
  valor: string;
  zona: string;
  componente_classe: string;
  componente_semaforo: string;
  componente_churn: string;
  receita_total: string;
  grupos: number;
  fora_do_isc: number;
}

export interface RetratoDaCarteira {
  unidades: number;
  receita_total: string;
  grupos_travados: number;
  receita_travada: string;
  percentual_travado: string;
}

export interface FaixaDeClasse {
  classe: string;
  minimo: number;
  maximo: number;
  unidades: number;
  percentual: string;
  dentro_da_meta: boolean;
}

/** Os nove direcionadores da régua de porte. `null` = "não se aplica ao escopo contratado" —
 * fora da média, nunca zero (ver `direcionadoresDePorte.ts`). */
export interface DirecionadoresDePorte {
  documentos_fiscais_mes: number | null;
  lancamentos_contabeis_mes: number | null;
  pagamentos_mes: number | null;
  contas_bancarias: number | null;
  conciliacoes_cartao_mes: number | null;
  empregados_clt: number | null;
  admissoes_desligamentos_mes: number | null;
  cnpjs_no_escopo: number | null;
  tomadores_de_servico: number | null;
}

export interface VolumetriaEntrada extends Partial<DirecionadoresDePorte> {
  servicos_contratados_alem_do_primeiro?: number;
  tem_consolidacao_de_grupo?: boolean;
  e_auditada?: boolean;
}

export interface SugestaoDePorte {
  calculavel: boolean;
  pontuacao: string | null;
  porte: string | null;
  horas_base: number | null;
  direcionadores_aplicados: number;
}

export interface EdicaoDePorte extends VolumetriaEntrada {
  autor: string;
  porte?: string;
}

export interface PorteDoGrupo extends DirecionadoresDePorte {
  servicos_contratados_alem_do_primeiro: number;
  tem_consolidacao_de_grupo: boolean;
  e_auditada: boolean;
  porte: string | null;
  porte_definido_por: string | null;
  porte_definido_em: string | null;
  porte_justificativa?: string | null;
}

export interface EdicaoDeNotas {
  autor: string;
  motivo: string;
  complexidade?: number;
  disciplina?: number;
  risco?: number;
  cross_sell?: number;
  adimplencia?: number;
  semaforo?: number;
  churn?: number;
  respostas?: RespostasDaAvaliacao;
}

export interface ResultadoDaEdicao {
  item: ItemDaCarteira;
  isc: IscDaCarteira | null;
  avisos: string[];
}

export interface CelulaDeMix {
  porte: string;
  cargo: string;
  mix_percentual: string;
}

export interface Parametros {
  id: number;
  criado_em: string;
  autor: string;
  motivo: string;
  peso_receita: string;
  peso_rentabilidade: string;
  peso_cross_sell: string;
  peso_complexidade: string;
  peso_disciplina: string;
  peso_risco: string;
  peso_adimplencia: string;
  corte_a: string;
  corte_b: string;
  trava_de_adimplencia: number;
  churn_alto: number;
  imposto: string;
  teto_de_atrito: string;
  atrito_nota_1: string;
  atrito_nota_2: string;
  atrito_nota_3: string;
  atrito_nota_4: string;
  atrito_nota_5: string;
  corte_margem_2: string;
  corte_margem_3: string;
  corte_margem_4: string;
  corte_margem_5: string;
  horas_micro: number;
  horas_pequeno: number;
  horas_medio: number;
  horas_grande: number;
  horas_extra_grande: number;
  taxa_socio_senior: string;
  taxa_socio_junior: string;
  taxa_supervisor: string;
  taxa_analista_senior: string;
  taxa_analista_pleno: string;
  taxa_analista_junior: string;
  mix: CelulaDeMix[];
  custo_hora: Record<string, string>;
}

export interface CelulaDeMixEntrada {
  porte: string;
  cargo: string;
  mix_percentual: number;
}

export interface EdicaoDeParametros {
  autor: string;
  motivo: string;
  peso_receita: number;
  peso_rentabilidade: number;
  peso_cross_sell: number;
  peso_complexidade: number;
  peso_disciplina: number;
  peso_risco: number;
  peso_adimplencia: number;
  corte_a: number;
  corte_b: number;
  trava_de_adimplencia: number;
  churn_alto: number;
  imposto: number;
  teto_de_atrito: number;
  atrito_nota_1: number;
  atrito_nota_2: number;
  atrito_nota_3: number;
  atrito_nota_4: number;
  atrito_nota_5: number;
  corte_margem_2: number;
  corte_margem_3: number;
  corte_margem_4: number;
  corte_margem_5: number;
  horas_micro: number;
  horas_pequeno: number;
  horas_medio: number;
  horas_grande: number;
  horas_extra_grande: number;
  taxa_socio_senior: number;
  taxa_socio_junior: number;
  taxa_supervisor: number;
  taxa_analista_senior: number;
  taxa_analista_pleno: number;
  taxa_analista_junior: number;
  mix: CelulaDeMixEntrada[];
}

export interface ClassificacaoDaCarteira {
  referencia: string | null;
  versao_dos_parametros: string | null;
  isc: IscDaCarteira | null;
  retrato: RetratoDaCarteira | null;
  por_classe: Record<string, number>;
  distribuicao_por_classe: FaixaDeClasse[];
  itens: ItemDaCarteira[];
  avisos: string[];
  periodo?: PeriodoDeAvaliacao | null;
  janela?: JanelaDeRentabilidade | null;
  /** Clientes novos, sem leitura: fora do ISC, do retrato e da distribuição por classe. */
  novos?: ClienteNovo[];
}

export interface AnaliseDaCarteira {
  texto: string;
  gerada_em: string;
  gerada_por: string;
  modelo: string;
  custo_usd: string | null;
}

export interface RevisaoDaCarteira {
  id: number;
  mes_de_referencia: string;
  registrada_em: string;
  registrada_por: string;
  isc_valor: string;
  isc_zona: string;
  componente_classe: string;
  componente_semaforo: string;
  componente_churn: string;
  grupos: number;
  receita_total: string;
  grupos_travados: number;
  receita_travada: string;
  percentual_travado: string;
  baseado_em_referencia: string;
}

// ------------------------------------------------------------ SDR de IA
export interface MensagemDoSdr {
  id: number;
  autor: "Lead" | "IA" | "Equipe";
  enviada_em: string;
  texto: string;
  intencao: string | null;
  confianca: string | null;
  fallback: boolean;
  termo_nao_reconhecido: string | null;
  tom: string | null;
  /** Enviada, entregue, lida ou falhou: as da Critério pelo WhatsApp (14/10/2026). Nas respostas da IA que não
   * saíram (23/10/2026): rascunho, descartada ou bloqueada. */
  entrega?: string | null;
  /** Fase 1 do SDR de IA (23/10/2026): custo, modelo, caminho (leve, principal, regra, trava) e a anotação do servidor. */
  custo_usd?: string | null;
  modelo?: string | null;
  rota?: string | null;
  observacao?: string | null;
}

export interface ConversaDoSdr {
  id: number;
  lead_id: number;
  canal: string;
  iniciada_em: string;
  encerrada_em: string | null;
  desfecho: string | null;
  motivo_transbordo: string | null;
  destino_transbordo: string | null;
  atendida_em: string | null;
  nota: number | null;
  /** A última mensagem do lead: abre a janela de 24 h do WhatsApp (14/10/2026). */
  ultima_do_lead_em?: string | null;
  /** Com a equipe desde (23/10/2026): a IA não responde mais nesta conversa. */
  equipe_desde?: string | null;
  equipe_motivo?: string | null;
  atendida_por?: string | null;
  mensagens: MensagemDoSdr[];
}

export interface ParametrosDoSdr {
  custo_hora_sdr: string | null;
  minutos_por_conversa: number | null;
  cotacao_dolar: string | null;
  atualizado_por: string | null;
  atualizado_em: string | null;
}

export interface InvestimentoEmMidia {
  id: number;
  mes: string;
  canal: string;
  valor: string;
}

/** Percentual com a conta à vista. `valor` é nulo quando não há denominador. */
export interface Taxa {
  numerador: number;
  denominador: number;
  valor: number | null;
}

export interface Contagem {
  nome: string;
  quantidade: number;
}

export interface IndicadorDoSdr {
  valor: number | null;
  avaliacao: string | null;
  meta: string | null;
}

export interface LinhaDeOrigem {
  origem: string;
  leads: number;
  responderam: Taxa;
  qualificados: Taxa;
  reunioes: number;
  midia: string | null;
  custo_por_lead: string | null;
  custo_por_qualificado: string | null;
  avaliacao_resposta: string | null;
  avaliacao_qualificados: string | null;
  avaliacao_custo: string | null;
}

export interface PainelDoSdr {
  mes: string;
  origem: string | null;
  leads: number;
  responderam: number;
  com_desfecho: number;
  em_andamento: number;
  qualificados: number;
  fora_do_perfil: number;
  reunioes: number;
  qualificados_sobre_leads: Taxa;
  qualificados_sobre_responderam: Taxa;
  qualificacao_concluida: Taxa;
  transbordo: Taxa;
  parou: Taxa;
  reunioes_sobre_qualificados: Taxa;
  indicador_qualificacao: IndicadorDoSdr;
  indicador_transbordo: IndicadorDoSdr;
  indicador_reuniao: IndicadorDoSdr;
  tma_segundos: number | null;
  primeira_resposta: IndicadorDoSdr;
  csat: IndicadorDoSdr;
  notas: number;
  satisfeitos: Taxa;
  por_origem: LinhaDeOrigem[];
  interesses: Contagem[];
  confianca: { media: number | null; respostas: number; faixas: Contagem[]; abaixo_de_0_6: Taxa };
  falhas_por_resposta: Taxa;
  falhas_por_conversa: Taxa;
  indicador_falhas: IndicadorDoSdr;
  termos: Contagem[];
  funil: { nome: string; leads: number; saidas: Contagem[] }[];
  gatilhos: Contagem[];
  descartes: Contagem[];
  tom: Contagem[];
  portes: Contagem[];
  destinos: {
    destino: string;
    transbordos: number;
    atendidos: number;
    espera_media_min: number | null;
    avaliacao: string | null;
  }[];
  com_dados_da_empresa: number;
  oportunidades: number;
  custo_poupado: {
    calculavel: boolean;
    falta: string[];
    conversas_concluidas: number;
    custo_por_conversa: string | null;
    bruto: string | null;
    custo_ia: string | null;
    liquido: string | null;
    mensagens_sem_custo: number;
  };
  anterior: {
    qualificados: number;
    qualificacao_concluida: number | null;
    transbordo: number | null;
    tma_segundos: number | null;
    csat: number | null;
  } | null;
}

/** Um serviço do catálogo (`GET /api/servicos`). Sem preço, de propósito. */
export interface ServicoDoCatalogo {
  nome: string;
  nome_por_extenso: string | null;
  linha: "C1" | "C2";
  recorrente: boolean;
  /** 13 (contábil, DP) ou 12 (financeiro): o preço anual é mensal × isso. Os outros seguem as parcelas. */
  meses_no_ano?: number | null;
  para_quem: string;
  perguntas: { texto: string; direcionador: string | null }[];
  fora_do_perfil: string[];
  transbordo: string;
  nomes_antigos: string[];
  rascunho: boolean;
  /** Quando há temas, escolher um é obrigatório. */
  temas: { nome: string; perguntas: { texto: string; direcionador: string | null }[] }[];
}

/** Um "Outro" registrado: o que o lead pediu fora do catálogo. */
export interface PedidoDeServicoNovo {
  onde: "Oportunidade" | "Lead";
  id: number;
  nome: string;
  descricao: string;
  registrado_em: string;
}

/** Questionário para proposta enviado pelo cliente no site e trazido pelo "Buscar questionários" (01/10/2026). */
export interface QuestionarioResumo {
  id: number;
  recebido_em: string;
  razao_social: string;
  nome_fantasia: string | null;
  cnpj: string;
  contato_nome: string;
  contato_cargo: string | null;
  /** "Importado" ou "Precisa de você". */
  situacao: string;
  cliente_novo: boolean;
  o_que_fez: string;
  grupo_id: number | null;
  grupo_nome: string | null;
  oportunidade_id: number | null;
  /** Só em "Precisa de você": a oportunidade em aberto que já existia para o CNPJ. */
  oportunidade_em_aberto_id: number | null;
  porte_crm: string | null;
  porte_site: string | null;
  tem_pdf: boolean;
  /** Q-1001… (11/11/2026). Vazio só nos antigos ainda não numerados. */
  numero?: string | null;
  /** Parado porque a mesma empresa já tinha enviado: resolve-se comparando os envios. */
  comparar_envios?: boolean;
}

/** Os envios da mesma empresa lado a lado (amostra aprovada por Eduardo em 11/11/2026). */
export interface EnvioComparado {
  id: number;
  numero: string | null;
  recebido_em: string;
  contato_nome: string;
  chave_do_preenchedor: string | null;
  situacao: string;
  oportunidade_id: number | null;
}

export interface CampoComparado {
  chave: string;
  secao: number;
  rotulo: string;
  /** Por id de envio (a chave vem como texto no JSON). */
  valores: Record<string, string | null>;
  /** igual: todos iguais · diferente: escolher · completa: só um preencheu. */
  estado: "igual" | "diferente" | "completa" | "vazio";
  sugestao: number | null;
}

export interface ComparacaoDosEnvios {
  envios: EnvioComparado[];
  campos: CampoComparado[];
}

export type SituacaoDoPainel =
  | "precisa_de_voce" | "aguardando_proposta" | "proposta_enviada" | "em_espera" | "aceita" | "perdida";

export interface LinhaDoPainel extends QuestionarioResumo {
  servicos: string[];
  situacao_do_painel: SituacaoDoPainel;
  proposta_numero: string | null;
  proposta_enviada_em: string | null;
  motivo_da_perda: string | null;
  dias_uteis_aguardando: number | null;
}

export interface PainelDeQuestionarios {
  numeros: {
    recebidos: number;
    /** O mesmo número de dias logo antes do período; sem período, null. */
    recebidos_antes: number | null;
    aguardando: number;
    aguardando_atrasados: number;
    enviados: number;
    media_de_dias_ate_a_proposta: string | null;
    precisam_de_voce: number;
  };
  itens: LinhaDoPainel[];
}

export interface SecaoDeRespostas {
  numero: number;
  titulo: string;
  respostas: { rotulo: string; valor: string }[];
}

/** A busca automática dos questionários (02/10/2026): a última, a próxima e a falha, se houve. */
export interface EstadoDaBusca {
  automatica: boolean;
  intervalo_minutos: number;
  ultima_em: string | null;
  ultima_manual: boolean;
  novos: number;
  erro: string | null;
  avisos: string[];
  proxima_em: string | null;
}

export interface ResultadoDaBusca {
  buscado_em: string;
  novos: QuestionarioResumo[];
  avisos: string[];
}

export interface QuestionarioDaOportunidade {
  id: number;
  recebido_em: string;
  versao: string;
  contato_nome: string;
  contato_cargo: string | null;
  contato_email: string | null;
  contato_celular: string | null;
  servicos: string[];
  porte_crm: string | null;
  porte_site: string | null;
  pontuacao: string | null;
  horas_base: number | null;
  nota_complexidade: number;
  fatores_complexidade: { id: string; rotulo: string }[];
  nota_risco: number;
  fatores_risco: { id: string; rotulo: string }[];
  /** [texto, área] */
  pontos_de_atencao: [string, string][];
  notas_emitidas: number | null;
  notas_recebidas: number | null;
  tem_pdf: boolean;
}

/** Proposta em PowerPoint (01/10/2026). Dinheiro chega como texto decimal ("6900.00"). */
export type TipoDeMatriz = "Contábil" | "Financeiro";

export interface SugestaoDePreco {
  porte: string;
  porte_confirmado: boolean;
  horas_base: string;
  complexidade: number;
  complexidade_informada: boolean;
  risco: number;
  risco_informado: boolean;
  disciplina: number;
  atrito: string;
  horas: string;
  custo_hora: string;
  custo: string;
  imposto: string;
  margem_alvo: string;
  origem_da_margem: string;
  bruto: string;
  liquido: string;
}

export interface EntradaDaProposta {
  matriz: TipoDeMatriz;
  cliente: string;
  tratamento: string;
  contextualizacao: string;
  valor_contabil: string | null;
  valor_dp: string | null;
  horas_contabil: number | null;
  horas_dp: number | null;
  plano_bpo: string | null;
  plano_plus: string | null;
  plano_cfo: string | null;
}

export interface PropostaResumo {
  id: number;
  numero: string;
  matriz: TipoDeMatriz;
  gerada_em: string;
  valor_liquido: string | null;
  valor_bruto: string | null;
  enviada_em: string | null;
  enviada_por: string | null;
  arquivo: string;
}

export interface MatrizResumo {
  id: number;
  tipo: TipoDeMatriz;
  nome_arquivo: string;
  enviada_em: string;
  enviada_por: string;
  encontrados: number;
  obrigatorios: number;
  faltando: string[];
  desconhecidos: string[];
  utilizavel: boolean;
}

export interface AbaDaProposta {
  matriz_sugerida: TipoDeMatriz;
  servicos: string[];
  tem_dp: boolean;
  sugestao: SugestaoDePreco | null;
  sem_sugestao: string | null;
  /** O preço sugerido (apurado pelo questionário) ao múltiplo de R$ 50. */
  contabil_apurado: string | null;
  /** A base do DP (R$ 50 por colaborador); null sem DP ou sem colaboradores informados. */
  colaboradores: {
    clt: number | null;
    pjs_estagiarios: number | null;
    jovens_aprendizes: number | null;
    total: number;
    valor_por_colaborador: string;
    valor_dp: string;
  } | null;
  valor_da_hora_de_consulta: string;
  rascunho: EntradaDaProposta;
  perfil: Record<string, string>;
  imposto: string;
  matrizes: Record<TipoDeMatriz, MatrizResumo | null>;
  revisores: string[];
  proximo_numero: string;
  propostas: PropostaResumo[];
  /** Os campos do perfil que vieram da reunião com o lead (10/10/2026). */
  perfil_da_reuniao?: string[];
  /** Da mais recente para a mais antiga. */
  reunioes_com_o_lead?: ReuniaoComLead[];
}

/** A reunião com o lead pelo Granola, template [Potencial Cliente] (10/10/2026). Só o resumo da nota. */
export interface ReuniaoComLead {
  id: number;
  data: string;
  participantes: string | null;
  link_do_granola: string | null;
  resumo_do_granola: string;
  ciencia_da_gravacao: boolean;
  contextualizacao_aplicada: boolean;
  campos_aplicados: string[];
  registrada_por: string | null;
  registrada_em: string;
}

export interface CampoDoPerfilSugerido {
  campo: string;
  rotulo: string;
  valor: string;
  trecho: string | null;
  atual: string;
  /** O perfil já tem outro valor: vem desmarcado, com ⚠. */
  diverge: boolean;
}

export interface SugestaoDoContexto {
  contextualizacao: string;
  perfil: CampoDoPerfilSugerido[];
  nao_apareceu: string[];
  para_a_carta: string[];
  custo_usd: string | null;
}

export interface NovaReuniaoComLead {
  data: string;
  participantes?: string;
  link_do_granola?: string;
  resumo: string;
  ciencia_da_gravacao: boolean;
  contextualizacao: string | null;
  perfil: Record<string, string>;
  /** A nota que chegou do Granola e foi usada aqui: passa a "Usada". */
  nota_do_granola_id?: number;
}

export interface ConfiguracaoDeProposta {
  proximo_numero: number;
  revisores: string[];
  plano_bpo: string;
  plano_plus: string;
  plano_cfo: string;
  imposto: string;
  ultimo_usado: string | null;
}

export interface MarcadorDeProposta {
  nome: string;
  descricao: string;
  obrigatorio_em: TipoDeMatriz[];
}

export interface MatrizesDeProposta {
  em_uso: Record<TipoDeMatriz, MatrizResumo | null>;
  marcadores: MarcadorDeProposta[];
}

/* ---------------------------------------------------------- ficha e pendências (E4, 02/10/2026) */

export type TipoDeCampoDaFicha = "texto" | "texto_longo" | "numero" | "data" | "uma" | "varias";

export interface CampoDaFicha {
  chave: string;
  rotulo: string;
  tipo: TipoDeCampoDaFicha;
  opcoes: string[];
  sub: boolean;
  valor: string | string[] | null;
  /** "Questionário", "Entrevista" ou null (sem resposta). */
  origem: "Questionário" | "Entrevista" | null;
  por: string | null;
  em: string | null;
}

export interface SecaoDaFicha {
  numero: number;
  titulo: string;
  no_escopo: boolean;
  /** A seção 9 (implantação) e as fora do escopo não contam como pendência da proposta. */
  conta_pendencia: boolean;
  respondidas: number;
  total: number;
  campos: CampoDaFicha[];
}

export interface Ficha {
  questionario_em: string | null;
  respondidas: number;
  total: number;
  revisores: string[];
  secoes: SecaoDaFicha[];
}

export interface PendenciaDaProposta {
  /** Regra automática ("volumes", "porte"…) ou "manual-<id>". */
  chave: string;
  descricao: string;
  automatica: boolean;
  aberta: boolean;
  responsavel: string | null;
  prazo: string | null;
  dias_de_atraso: number;
  feita_em: string | null;
  feita_por: string | null;
}

export interface PendenciasDaProposta {
  abertas: number;
  atrasadas: number;
  feitas: number;
  revisores: string[];
  itens: PendenciaDaProposta[];
}

export interface MudancaDePendencia {
  responsavel?: string | null;
  prazo?: string | null;
  feita?: boolean;
  por: string;
}

/* ------------------------------------------------------ acesso (E1, 02/10/2026) */

export interface ConfiguracaoDeEntrada {
  /** "senha": entra com e-mail e senha (issue #89); "microsoft": entra pela conta Microsoft
   * (desligado, código guardado); "local": sem login, só na máquina do CRM. */
  modo: "senha" | "microsoft" | "local";
  /** Só no modo Microsoft; no modo senha a API não manda. */
  tenant_id?: string | null;
  client_id?: string | null;
  escopo?: string | null;
}

/** Resposta do `POST /api/acesso/login` (modo senha). */
export interface SessaoAberta {
  token: string;
  /** ISO 8601. */
  expira_em: string;
  email: string;
  nome: string | null;
  perfil: string;
  administrador: boolean;
}

export interface Eu {
  modo: "senha" | "microsoft" | "local";
  email: string | null;
  nome: string | null;
  perfil: string;
  administrador: boolean;
  permissoes: string[];
}

export interface MenuDoCatalogo {
  chave: string;
  rotulo: string;
  funcionalidades: { chave: string; rotulo: string }[];
}

export interface PerfilDeAcesso {
  id: number;
  nome: string;
  administrador: boolean;
  permissoes: string[];
  pessoas: number;
}

export interface UsuarioDoCrm {
  id: number;
  email: string;
  nome: string | null;
  perfil_id: number;
  perfil: string;
  ativo: boolean;
  liberado_por: string | null;
  criado_em: string;
}

export interface Alteracao {
  id: number;
  quando: string;
  usuario_email: string;
  usuario_nome: string | null;
  acao: "criou" | "alterou" | "excluiu";
  tabela: string;
  registro_id: number | null;
  descricao: string | null;
  campo: string | null;
  antes: string | null;
  depois: string | null;
}

/** Funil do Sucesso do Cliente (02/10/2026): etapas, checklist e reuniões de resultado pela classe. */
export interface EtapaDoSucesso {
  chave: string;
  nome: string;
  participantes: string | null;
}

export interface TipoDeReuniao {
  chave: string;
  nome: string;
  meses: number;
  participantes: string;
  pauta: string[];
}

export interface ReuniaoDevida {
  tipo: string;
  ultima: string | null;
  /** Vazia: nenhuma registrada e sem data de entrada em curso (cliente anterior ao CRM). */
  proxima: string | null;
  atrasada: boolean;
  dias_de_atraso: number | null;
}

export interface GrupoNoFunilDoSucesso {
  grupo_id: number;
  nome: string;
  etapa: string;
  classe: string | null;
  itens_feitos: string[];
  etapa_desde: string | null;
  em_curso_desde: string | null;
  /** Só em curso: em_dia · atrasada · sem_classe. */
  situacao: "em_dia" | "atrasada" | "sem_classe" | null;
  reunioes: ReuniaoDevida[];
  ajustes_pendentes: number;
  /** Pendentes com prazo vencido. */
  ajustes_atrasados: number;
  ajustes_feitos: number;
  /** Contratos ativos, em bruto, como o MRR. */
  mrr_bruto: string;
  /** Oportunidades abertas no Funil comercial a partir das reuniões, ainda não decididas (03/10/2026). */
  vendas_abertas: number;
  /** Das abertas, as recorrentes: valor por mês. */
  vendas_por_mes: string;
  /** Das abertas, as de projeto: valor total. Não se soma com o mensal. */
  vendas_em_projeto: string;
}

/** A bimestral interna da carteira (Head do BPO e CEO da Critério), 03/10/2026. */
export interface ReuniaoDaCarteiraDevida {
  nome: string;
  participantes: string;
  pauta: string[];
  ultima: string | null;
  proxima: string;
  atrasada: boolean;
  dias_de_atraso: number | null;
}

export interface ReuniaoDaCarteira {
  id: number;
  data: string;
  participantes: string | null;
  resumo: string | null;
  correcoes_de_rota: string | null;
  registrada_por: string | null;
}

export interface CarteiraComReunioes {
  devida: ReuniaoDaCarteiraDevida;
  reunioes: ReuniaoDaCarteira[];
}

export interface FunilDoSucesso {
  etapas: EtapaDoSucesso[];
  checklist: Record<string, { chave: string; rotulo: string }[]>;
  tipos: TipoDeReuniao[];
  /** Nome dos tipos que só aparecem no histórico (bimestral e anual, antes de 03/10/2026). */
  tipos_antigos: Record<string, string>;
  cadencia: Record<string, string[]>;
  /** O que a Critério quer com cada classe. */
  intencao: Record<string, string>;
  carteira: ReuniaoDaCarteiraDevida;
  grupos: GrupoNoFunilDoSucesso[];
}

/** Um novo negócio anotado na ata; com `oportunidade_id`, aberto no Funil comercial. */
export interface OportunidadeDaReuniao {
  id: number;
  lacuna: string;
  servico: string;
  servico_tema: string | null;
  valor: string | null;
  recorrente: boolean;
  oportunidade_id: number | null;
  /** A situação dela no Funil comercial, agora. */
  situacao: string | null;
}

export interface ReuniaoDeResultado {
  id: number;
  tipo: string;
  data: string;
  participantes: string | null;
  pauta: string | null;
  dashboard: string | null;
  resumo: string | null;
  decisoes: string | null;
  pendencias_do_cliente: string | null;
  pontos_sensiveis: string | null;
  proximos_passos: string | null;
  estrategia_e_desafios: string | null;
  tem_transcricao: boolean;
  registrada_por: string | null;
  criado_em: string;
  ajustes: AjusteTecnico[];
  oportunidades: OportunidadeDaReuniao[];
}

/** Um ajuste que a reunião identificou e a área técnica faz (02/10/2026). */
export interface AjusteTecnico {
  id: number;
  reuniao_id: number;
  reuniao_tipo: string;
  reuniao_data: string;
  grupo_id: number;
  grupo_nome: string;
  descricao: string;
  responsavel_email: string;
  responsavel_nome: string | null;
  prazo: string | null;
  feito_em: string | null;
  feito_por: string | null;
  observacao: string | null;
}

export interface ResponsavelPorAjuste {
  email: string;
  nome: string | null;
  perfil: string;
}

/** Rascunho da ata pela IA: nada é gravado até registrar a reunião. */
export interface RascunhoDaAta {
  resumo: string;
  decisoes_do_cliente: string[];
  ajustes: {
    descricao: string;
    prazo: string | null;
    /** O nome como a ata citou. */
    responsavel_citado: string | null;
    /** Quem é, entre os que recebem ajustes; vazio se não deu para saber. */
    responsavel_email: string | null;
    trecho: string | null;
  }[];
  pendencias_do_cliente: string[];
  pontos_sensiveis: string[];
  estrategia_e_desafios: string;
  oportunidades: {
    lacuna: string;
    /** Do catálogo; vazio se a IA citou um serviço que não existe. */
    servico: string | null;
    servico_tema: string | null;
    valor: string | null;
    recorrente: boolean;
    trecho: string | null;
  }[];
  custo_usd: string | null;
}

export interface NovaReuniaoDeResultado {
  tipo: string;
  data: string;
  participantes?: string;
  pauta?: string;
  dashboard?: string;
  resumo?: string;
  decisoes?: string;
  pendencias_do_cliente?: string;
  pontos_sensiveis?: string;
  proximos_passos?: string;
  transcricao?: string;
  estrategia_e_desafios?: string;
  ajustes?: { descricao: string; responsavel_email: string; prazo: string | null }[];
  oportunidades?: {
    lacuna: string;
    servico: string;
    servico_tema: string | null;
    valor: string | null;
    abrir_no_funil: boolean;
  }[];
  /** A nota que chegou do Granola e foi usada aqui: passa a "Usada". */
  nota_do_granola_id?: number;
}

export interface CadenciaDeReunioes {
  cadencia: Record<string, string[]>;
  intencao: Record<string, string>;
  alterado_por: string | null;
  alterado_em: string | null;
}

/** Base de conhecimento do SDR de IA (03/10/2026). */
export interface FichaDaBase {
  id: number;
  codigo: string | null;
  titulo: string;
  bloco: string;
  servico: string | null;
  texto: string | null;
  nunca_dizer: string | null;
  como_o_lead_pergunta: string | null;
  fonte: string | null;
  dono: string | null;
  depende_de_hipotese: boolean;
  situacao: string;
  validade: string | null;
  aprovada_por: string | null;
  aprovada_em: string | null;
  atualizado_em: string;
  vencida: boolean;
  vale_para_a_ia: boolean;
  problemas_para_aprovar: string[];
  /** Código da carga inicial: não se edita (M1, 04/10/2026). */
  codigo_travado: boolean;
}

export interface BlocoDaBase {
  bloco: string;
  total: number;
  valem: number;
  em_revisao: number;
  rascunhos: number;
  vencidas: number;
  vai_para_a_ia: boolean;
}

export interface BaseDeConhecimento {
  blocos: BlocoDaBase[];
  situacoes: string[];
  fichas: FichaDaBase[];
  /** Bloco → o próximo código livre, para sugerir. */
  proximos_codigos: Record<string, string>;
}

export interface EdicaoDeFicha {
  codigo?: string | null;
  titulo?: string;
  bloco?: string;
  servico?: string | null;
  texto?: string | null;
  nunca_dizer?: string | null;
  como_o_lead_pergunta?: string | null;
  fonte?: string | null;
  dono?: string | null;
  depende_de_hipotese?: boolean;
}

/** Inteligência de Conversão (03/10/2026): o plano de MRR. Valores em reais vêm como texto. */
export type NomeDoCenario = "alerta" | "previsto" | "otimista";
export type ChaveDaSituacao = "no_ritmo" | "atencao" | "abaixo";

export interface CenarioDoPlano {
  bpo_por_mes: string;
  ticket_contabil: string;
  com_contratos_previstos: boolean;
}

export interface ContratoPrevistoDoPlano {
  descricao: string;
  mes: string;
  valor: string;
  atipico: boolean;
}

export interface PremissasDoPlano {
  meta_liquida: string;
  inicio: string;
  fim: string;
  inicio_da_projecao: string;
  ponto_de_partida: string;
  mrr_de_partida: string;
  churn_anual_pct: string;
  bpo_ticket: string;
  bpo_teto: string;
  contabil_vagas: string;
  atipico_vagas: string;
  escada_prazo_meses: number;
  plus_acrescimo: string;
  plus_pct: string;
  cfo_acrescimo: string;
  cfo_pct: string;
  alerta: CenarioDoPlano;
  previsto: CenarioDoPlano;
  otimista: CenarioDoPlano;
  contratos_previstos: ContratoPrevistoDoPlano[];
  /** As quatro fases (04/10/2026). Vazias: o previsto usa a taxa histórica do CRM. */
  taxa_lead_reuniao_pct?: string | null;
  taxa_reuniao_proposta_pct?: string | null;
  taxa_conversao_pct?: string | null;
  icp_alvo_pct?: string | null;
  indicacoes_por_mes?: string | null;
  primeiro_contato_horas?: string | null;
  ciclo_alvo_dias?: string | null;
  aderencia_alvo_pct?: string | null;
}

export interface SituacaoDoPlano {
  chave: ChaveDaSituacao;
  percentual: string | null;
}

export interface LinhaPrevistaDoPlano {
  mes: string;
  contabil: string;
  bpo: string;
  escada: string;
  churn: string;
  acumulado: string;
  contratos_bpo: string;
  contratos_contabil: string;
}

export interface CenarioProjetado {
  nome: NomeDoCenario;
  contabil: string;
  bpo: string;
  escada: string;
  churn: string;
  bruto: string;
  liquido: string;
  percentual_da_meta: string | null;
  linhas: LinhaPrevistaDoPlano[];
}

export interface LinhaRealizadaDoPlano {
  mes: string;
  novo_contabil: string;
  novo_bpo: string;
  escada: string;
  outros: string;
  perdas: string;
  acumulado: string;
  contratos_contabil: number;
  contratos_bpo: number;
}

export interface MotorDoPlano {
  motor: "bpo" | "contabil" | "escada" | "perdas" | "outros";
  rotulo: string;
  previsto_no_plano: string | null;
  previsto_ate_hoje: string | null;
  realizado: string;
  situacao: SituacaoDoPlano | null;
  ajuste: string;
}

export interface PlanoDeMrr {
  hoje: string;
  premissas: PremissasDoPlano & { alterado_por: string | null; alterado_em: string | null };
  meta: {
    meta_liquida: string;
    realizado: string;
    previsto_ate_hoje: string;
    alerta_ate_hoje: string;
    situacao: SituacaoDoPlano;
    percentual_da_meta: string;
    meses_restantes: number;
    ritmo_necessario: string | null;
  };
  cenarios: CenarioProjetado[];
  realizado: LinhaRealizadaDoPlano[];
  motores: MotorDoPlano[];
  aviso: string | null;
}

export interface CenariosDoServico {
  servico: string;
  contratos: number;
  contratos_recorrentes: number;
  limite_do_atipico: string | null;
  conservador: string | null;
  base: string | null;
  otimista: string | null;
  atipicos: number;
  atipico_minimo: string | null;
  atipico_medio: string | null;
  atipico_maximo: string | null;
}

/** Inteligência de Conversão › as quatro fases do cliente (04/10/2026). */
export type UnidadeDoIndicador = "numero" | "pct" | "reais" | "horas" | "dias";

export interface IndicadorDaFase {
  rotulo: string;
  unidade: UnidadeDoIndicador;
  previsto: string | null;
  realizado: string | null;
  nota: string | null;
  /** Abre a composição (10/10/2026); vazio = sem lista. */
  chave?: string;
  /** Como o número é calculado: aparece ao passar o mouse. */
  explicacao?: string;
}

/** Um item que compõe um número das quatro fases (10/10/2026). */
export interface LinhaDaFase {
  titulo: string;
  grupo_id?: number | null;
  detalhe: string | null;
  data: string | null;
  valor: string | null;
  /** Conta no numerador; fora: a base de uma taxa. */
  entra: boolean;
}

export interface FaseDoCliente {
  chave: "atracao" | "engajamento" | "conversao" | "pos_venda";
  titulo: string;
  pergunta: string;
  kpi: IndicadorDaFase;
  apoio: IndicadorDaFase[];
  situacao: SituacaoDoPlano | null;
  ajuste: string;
}

export interface EtapaDaCadeia {
  chave: string;
  rotulo: string;
  previsto: string | null;
  realizado: string | null;
  taxa_prevista: string | null;
  taxa_realizada: string | null;
  explicacao?: string;
}

export interface FasesDoMes {
  mes: string;
  meses: string[];
  mes_fechado: boolean;
  tem_previsto: boolean;
  cadeia: EtapaDaCadeia[];
  gargalo: string | null;
  gargalo_texto: string | null;
  fases: FaseDoCliente[];
  taxas: Record<string, { valor: string | null; origem: "premissa" | "historico" | "sem_dado" }>;
  aviso: string | null;
}

/** Configurações › Integrações (07/10/2026). Segredo nunca vem: só os 4 últimos em `final`. */
export interface CampoDeIntegracao {
  chave: string;
  rotulo: string;
  segredo: boolean;
  /** "tela", "servidor" (variável de ambiente antiga), "padrão" ou "vazio". */
  origem: string;
  valor: string | null;
  final: string | null;
  ilegivel: boolean;
  padrao: string;
  ajuda: string;
  exemplo: string;
  opcoes: string[];
}

export interface GrupoDeIntegracao {
  chave: string;
  titulo: string;
  testavel: boolean;
  envia_teste: boolean;
  configurado: boolean;
  /** Uma frase sobre o funcionamento, quando há (o recebimento do WhatsApp, 14/10/2026). */
  situacao?: string | null;
  campos: CampoDeIntegracao[];
  alterado_por: string | null;
  alterado_em: string | null;
}

export interface Integracoes {
  grupos: GrupoDeIntegracao[];
}

/** Notas do Granola chegando sozinhas (amostra aprovada por Eduardo em 23/10/2026). */
export interface NotaDoGranola {
  id: number;
  tipo: "Reunião com o lead" | "Reunião de Resultado";
  titulo: string;
  data: string;
  participantes: string | null;
  link: string | null;
  motivo: string | null;
  resumo: string | null;
  /** Só da Reunião de Resultado, para montar a ata. */
  transcricao: string | null;
  chegou_em: string;
}

export interface BuscaDoGranola {
  em: string;
  lidas: number;
  novas: number;
  a_usar: number;
  precisam: number;
  erro: string | null;
  aviso: string | null;
}

export interface SituacaoDoGranola {
  ligada: boolean;
  ultima: BuscaDoGranola | null;
  proxima: string | null;
  precisam: NotaDoGranola[];
  oportunidades: { id: number; nome: string }[];
  grupos: { id: number; nome: string }[];
}

export interface ResultadoDoTeste {
  ok: boolean;
  mensagem: string;
  segundos: number;
  em: string;
}

/** KPIs da liderança (09/10/2026): os cinco da planilha, em MRR com 13 parcelas. Só Administrador. */
export interface ItemDoKpi {
  grupo: string;
  detalhe: string;
  valor: string;
  /** MRR novo e consultoria vendida (28/12/2026): o líquido ao lado do bruto, que é o `valor`. */
  liquido?: string | null;
  /** Conta no numerador; fora: a base do churn, quem ficou sem reunião na cobertura. */
  entra: boolean;
  /** O bloco da composição (13/10/2026): no churn, "saiu no ano" e "os demais da base". */
  secao?: string | null;
  /** Integralidade (15/10/2026): "Novos" ou "Passado", o cadastro, quem responde e os campos em falta. */
  corte?: string | null;
  cadastro?: string | null;
  responsavel?: string | null;
  faltam?: { campo: string; obrigatorio: boolean; chave?: string }[];
  /** O grupo do item (18/10/2026): o nome abre o card. Na integralidade, o registro com a lacuna. */
  grupo_id?: number | null;
  registro_id?: number | null;
  empresa_id?: number | null;
  contrato_id?: number | null;
}

export interface KpiDaLideranca {
  chave: string;
  titulo: string;
  /** `null` = sem dado. */
  valor: string | null;
  unidade: string;
  resumo: string;
  falta: string[];
  meta: string | null;
  extras: Record<string, string | number | null>;
  itens: ItemDoKpi[];
  /** Como o número é calculado: aparece ao passar o mouse (10/10/2026). */
  explicacao: string;
}

export interface KpisDaLideranca {
  mes: string;
  de: string;
  ate: string;
  /** O mês ainda não começou (28/12/2026): só MRR novo, consultoria vendida e ticket. */
  previsao?: boolean;
  kpis: KpiDaLideranca[];
}

/** Os números do funil que abrem "Ver composição" (10/10/2026). `propostas`: a linha de um recorte. */
export type IndicadorDoFunil =
  | "em_aberto" | "aceitas" | "ticket_recorrente" | "ciclo_medio" | "taxa_de_conversao"
  | "cobertura_proxima_acao" | "cobertura_volumetria" | "dependencia_de_canal" | "propostas" | "motivos_de_perda"
  | "prazo_ate_o_envio";

/** Uma oportunidade na lista de um número do funil. */
export interface ItemDaComposicao {
  id: number;
  nome: string;
  grupo: string;
  grupo_id?: number | null;
  servico: string | null;
  situacao: string;
  captador: string | null;
  tipo_canal: string | null;
  data_colocacao: string | null;
  data_aceite: string | null;
  data_envio_proposta?: string | null;
  proxima_acao: string | null;
  /** Conta no numerador (aceita, com próxima ação, da rede dos sócios); nas somas, sempre. */
  entra: boolean;
  parte: string;
  /** Preço mensal, MRR (ticket) ou dias (ciclo médio), conforme o indicador. */
  valor: string | null;
  anual: string | null;
  falta: string[];
}

/** Um contrato ou evento no realizado do plano de MRR (10/10/2026). Valor com sinal: perdas negativas. */
export interface ItemDoRealizado {
  linha: "bpo" | "contabil" | "escada" | "perdas" | "outros";
  categoria: string;
  grupo: string;
  grupo_id?: number | null;
  contrato_id: number;
  escopo: string | null;
  data: string | null;
  valor: string;
}

/** Um lead que compõe um número do Painel do SDR (10/10/2026). */
export interface ItemDoPainelDoSdr {
  lead_id: number;
  lead: string;
  contato: string;
  origem: string;
  criado_em: string;
  categoria: string;
  /** Conta no numerador; fora: a base da taxa. */
  entra: boolean;
  /** Minutos, nota ou confiança, conforme o número. */
  valor: number | null;
}

/** Prévia de "Migrar do CRM local" (10/10/2026): nada é gravado. */
export interface PreviaDaMigracao {
  criado_em: string;
  revisao_do_arquivo: string | null;
  revisao_da_nuvem: string | null;
  pode_migrar: boolean;
  motivo: string | null;
  registros_que_entram: number;
  registros_que_saem: number;
  linhas: { tabela: string; no_arquivo: number; na_nuvem: number; acao: "substitui" | "preserva" }[];
}

/** Um encerramento pelo anúncio (11/10/2026): o indicador de churn conta aqui; o MRR cai na saída. */
export interface SaidaAnunciada {
  categoria: "churn_cliente" | "churn_criterio";
  grupo_id: number;
  grupo: string;
  contrato_id: number;
  escopo: string | null;
  valor: string;
  anuncio: string;
  saida: string;
  motivo: string | null;
  iniciativa: string | null;
  /** A empresa do contrato encerrado (18/12/2026); contrato sem empresa: as do grupo, separadas por "; ". */
  razao_social?: string;
  cnpj?: string;
  /** O preço mensal do contrato como cadastrado. */
  honorario_mensal?: string | null;
}

/** Reajuste anual de julho pelo IPCA (13/10/2026). */
export type SituacaoDoReajuste = "Reajustar" | "Você decide" | "Adiado" | "Reajustado" | "Sem reajuste" | "Sem preço";

export interface LinhaDoReajuste {
  contrato_id: number;
  grupo: string;
  empresa: string | null;
  escopo: string | null;
  recorrente: boolean;
  situacao: SituacaoDoReajuste;
  observacao: string | null;
  base: string | null;
  base_presumida: boolean;
  /** Primeiro e último mês do IPCA usado (dia 1). */
  de: string | null;
  ate: string | null;
  meses: number | null;
  /** Acumulado em %, "6.1043". */
  ipca: string | null;
  meses_faltando: string[];
  preco_mensal: string | null;
  preco_anual: string | null;
  mensal_sugerido: string | null;
  anual_sugerido: string | null;
  adiado_para: number | null;
  aprovavel: boolean;
  reajustado: string | null;
}

export interface ReajusteDoAno {
  ano: number;
  ipca: { ultimo_mes: string | null; buscado_em: string | null; aviso: string | null };
  ipca_completo: boolean;
  linhas: LinhaDoReajuste[];
}

export interface MesDoIpca {
  mes: string;
  variacao: string;
}

export interface ItemDoReajuste {
  contrato_id: number;
  preco_mensal_novo?: string | null;
  preco_anual_novo?: string | null;
}

/** Campanhas de tráfego pago (13/10/2026): `GET /api/sdr/campanhas`, regras em `crm.domain.campanhas`. */
export interface EtapaDoCanal {
  chave: string;
  rotulo: string;
  quantidade: number;
  passagem: Taxa | null;
  custo: string | null;
}

export interface FunilDoCanal {
  canal: string;
  investimento: string | null;
  etapas: EtapaDoCanal[];
  mrr_novo: string;
  contratos_sem_preco: number;
  cac: string | null;
  lead_a_contrato: Taxa;
}

export interface LinhaDaCampanha {
  canal: string;
  campanha: string;
  leads: number;
  no_icp: Taxa;
  qualificados: Taxa;
  reunioes: number;
  contratos: number;
  mrr_novo: string;
  descartes: Contagem[];
  decisao: string;
  porque: string;
  investimento: string | null;
  /** "lido" (Meta Ads), "digitado" ou null sem investimento por campanha. */
  fonte: "lido" | "digitado" | null;
  custo_por_lead_icp: string | null;
  custo_por_reuniao: string | null;
}

export interface PainelDeCampanhas {
  mes: string;
  leads: number;
  total: FunilDoCanal | null;
  canais: FunilDoCanal[];
  campanhas: LinhaDaCampanha[];
  regua: {
    volume_minimo: number; icp_alvo_pct: string | null; qualificados_meta_pct: number; qualificados_alerta_pct: number;
    teto_de_custo: string;
  };
  prontidao: { ok: boolean; texto: string }[];
  /** A leitura automática de cada plataforma de anúncio (14/10/2026). */
  anuncios: { canal: string; configurada: boolean; lido_em: string | null }[];
}

/** Investimento de uma campanha no mês (13/10/2026): lido do Meta Ads ou digitado. */
export interface InvestimentoPorCampanha {
  id: number;
  mes: string;
  canal: string;
  campanha: string;
  valor: string;
  fonte: "lido" | "digitado";
  lido_em: string | null;
}

/** O que cada plataforma devolveu no "Atualizar dos anúncios" (14/10/2026). */
export interface ResultadoDaLeitura {
  canal: string;
  ok: boolean;
  lidas: number;
  gravadas: number;
  digitadas_mantidas: string[];
  erro: string | null;
}

export interface LeituraDosAnuncios {
  plataformas: ResultadoDaLeitura[];
  lido_em: string;
}

/** Configurações › Serviços e contratos (13/10/2026): o contrato de cada serviço do catálogo. */
export type ModeloDeContrato = "Recorrente padrão" | "Não recorrente v1.1";
export type ReajusteDoServico = "IPCA em julho" | "Caso a caso" | "Sem reajuste";

export interface ServicoNoContrato {
  servico: string;
  linha: "C1" | "C2";
  tipo: "Recorrente" | "Não recorrente";
  parcelas: number | null;
  temas: number;
  modelo: ModeloDeContrato;
  situacao_do_modelo: string;
  reajuste: ReajusteDoServico;
  modelos_possiveis: ModeloDeContrato[];
  reajustes_possiveis: ReajusteDoServico[];
  padrao: boolean;
}

/** Contrato recorrente gerado em Word pela matriz (14/10/2026). */
export interface MatrizDeContratoResumo {
  id: number;
  nome_arquivo: string;
  enviada_em: string;
  enviada_por: string;
  encontrados: string[];
  faltando: string[];
  desconhecidos: string[];
  em_condicao: boolean;
}

export interface MatrizDoContrato {
  modelo: string;
  em_uso: MatrizDeContratoResumo | null;
  marcadores: { nome: string; descricao: string; obrigatorio: boolean }[];
}

export interface CampoDoDocumento {
  nome: string;
  descricao: string;
  valor: string;
  origem: string;
}

export interface DocumentoDoContrato {
  modelo: string;
  recorrente: boolean | null;
  matriz: MatrizDeContratoResumo | null;
  problema: string | null;
  numero: string;
  campos: CampoDoDocumento[];
  gerado: { id: number; numero: string; gerado_em: string; gerado_por: string } | null;
}

export interface ConfiguracaoDoDocumento {
  proximo_numero: number;
  ultimo_usado: string | null;
  signatario: string | null;
  cargo_signatario: string | null;
  cpf_signatario: string | null;
  vencimento: number;
  excedente_dp: string;
}

/** Devolução das conversões ao Meta e ao Google (14/10/2026): `GET /api/sdr/conversoes`. */
export interface ResultadoDaRodada {
  plataforma: string;
  ligada: boolean;
  enviados: number;
  recusados: number;
  falhas: number;
  aviso: string | null;
}

export interface RodadaDeConversoes {
  em: string;
  plataformas: ResultadoDaRodada[];
}

export interface ResumoDasConversoes {
  mes: string;
  ligadas: Record<string, boolean>;
  linhas: {
    evento: string; rotulo: string; plataforma: string; enviados: number; recusados: number; falhas: number;
    sem_identificador: number; valor_enviado: number | null;
  }[];
  recusas: { lead: string; evento: string; plataforma: string; motivo: string; em: string }[];
  ultima_rodada: RodadaDeConversoes | null;
}

/** Leads do formulário do Meta entrando sozinhos (14/10/2026): `GET /api/sdr/leads-do-meta`. */
export interface ResultadoDaBuscaDeLeads {
  em: string;
  ligada: boolean;
  lidos: number;
  novos: number;
  erro: string | null;
}

export interface SituacaoDosLeadsDoMeta {
  ligada: boolean;
  ultima: ResultadoDaBuscaDeLeads | null;
}

/** Propostas em aberto · visão gerencial (14/10/2026), para a war room. */
export interface PropostaAberta {
  id: number;
  grupo: string;
  grupo_id?: number | null;
  nome: string;
  servico: string | null;
  etapa: string;
  temperatura: string | null;
  captador: string | null;
  anual: string;
  mensalizado: string;
  recorrente: boolean;
  em_on_hold_desde: string | null;
  on_hold_pela_originacao: boolean;
  dias_em_on_hold: number | null;
}

export interface LinhaDoQuadroDePropostas {
  etapa: string;
  quantas: number;
  anual: string;
  mensalizado: string;
  recorrente: string;
  pontual: string;
  quente: string;
  morno: string;
  frio: string;
  sem_classificacao: string;
}

export interface ConversaoDoQuadro {
  rotulo: string;
  aceitas: number;
  decididas: number;
  percentual: string | null;
}

export interface QuadroDePropostas {
  hoje: string;
  linhas: LinhaDoQuadroDePropostas[];
  total: LinhaDoQuadroDePropostas;
  conversao_do_ano: ConversaoDoQuadro;
  conversao_12_meses: ConversaoDoQuadro;
  enviadas_no_mes: number;
  enviadas_no_mes_em_aberto: string;
  mes_das_enviadas: string;
  on_hold_antigas: number;
  on_hold_antigas_mensalizado: string;
  resumo: string[];
  propostas: PropostaAberta[];
}

/** Mescla do questionário com uma oportunidade aberta (15/10/2026). */
export interface SugestaoDeMescla {
  oportunidade_id: number;
  nome: string;
  grupo_nome: string | null;
  situacao: string;
  servico: string | null;
  captador: string | null;
  data_colocacao: string | null;
  motivo: string;
}

export interface CampoDaMescla {
  campo: string;
  rotulo: string;
  no_card: string | null;
  no_questionario: string;
  acao: "preenche" | "igual" | "diferente" | "fica";
}

export interface PreviaDaMescla {
  oportunidade_id: number;
  oportunidade_nome: string;
  recusa: string | null;
  campos: CampoDaMescla[];
  fusao_de: string | null;
  fusao_em: string | null;
  cnpj_novo_no_grupo: string | null;
  duplicada_id: number | null;
  duplicada_nome: string | null;
  duplicada_intocada: boolean;
  duplicada_recusa: string | null;
}

/** Assinatura eletrônica pela Clicksign (18/10/2026): `GET /api/contratos/{id}/assinatura`. */
export interface SignatarioSugerido {
  nome: string;
  email: string;
  telefone: string | null;
  papel: string;
  origem: string;
}

export interface SignatarioDoEnvio {
  nome: string;
  email: string;
  telefone: string | null;
  papel: string;
  assinou_em: string | null;
}

export interface EnvioParaAssinatura {
  id: number;
  /** "crm" (enviado pelo CRM) ou "fora" (feito direto na Clicksign, com número do CRM no nome). */
  origem: "crm" | "fora";
  situacao: "em_assinatura" | "assinado" | "recusado" | "expirado" | "cancelado";
  situacao_texto: string;
  ambiente: string;
  nome_arquivo: string;
  prazo: string | null;
  enviado_em: string;
  enviado_por: string;
  concluido_em: string | null;
  motivo: string | null;
  ultimo_evento: string | null;
  ultimo_evento_em: string | null;
  signatarios: SignatarioDoEnvio[];
  /** O PDF assinado, na seção Documento assinado. */
  documento_anexado_id: number | null;
}

export interface AbaDaAssinatura {
  ligada: boolean;
  ambiente: string;
  autenticacao: string;
  pede_telefone: boolean;
  problema: string | null;
  sugeridos: SignatarioSugerido[];
  prazo_sugerido: string;
  atual: EnvioParaAssinatura | null;
  anteriores: EnvioParaAssinatura[];
}

export interface SignatarioNovo {
  nome: string;
  email: string;
  telefone: string | null;
  papel: string;
}

/** PDF anexado ao CRM: contrato assinado, proposta aceita ou aditivo, inclusive os antigos (18/10/2026). */
export type TipoDeDocumento = "contrato" | "proposta" | "aditivo";
export type SituacaoDaLeitura = "pendente" | "lendo" | "lida" | "falhou" | "conferida" | "parada";

export interface SugestaoDoDocumento {
  grupo_id: number | null;
  grupo_nome: string | null;
  empresa_id: number | null;
  contrato_id: number | null;
  oportunidade_id: number | null;
  /** "pelo número", "pelo CNPJ" ou por que não achou. */
  motivo: string | null;
}

export interface DocumentoAnexado {
  id: number;
  tipo: TipoDeDocumento;
  nome_arquivo: string;
  tamanho: number;
  origem: "tela" | "lote" | "clicksign";
  enviado_em: string;
  enviado_por: string;
  substituido_em: string | null;
  leitura_situacao: SituacaoDaLeitura;
  leitura_erro: string | null;
  tipo_lido: string | null;
  grupo_id: number | null;
  grupo_nome: string | null;
  contrato_id: number | null;
  oportunidade_id: number | null;
  numero_no_documento: string | null;
  data_do_documento: string | null;
  conferido_em: string | null;
  conferido_por: string | null;
  sugestao: SugestaoDoDocumento | null;
  cnpjs_lidos: string[];
  razao_social_lida: string | null;
  custo_usd: string | null;
}

export interface LinhaDaConferencia {
  campo: string;
  rotulo: string;
  tipo_do_valor: "data" | "dinheiro" | "inteiro" | "texto";
  no_crm: string;
  lido: string;
  pagina: number;
  trecho: string;
  situacao: "igual" | "diferente" | "novo" | "nao_achou" | "informativo";
  destino: "contrato" | "oportunidade" | "documento" | "nenhum";
  gravavel: boolean;
  motivo: string | null;
  /** Sugestão de marcação: novo e gravável. Diferente nunca vem marcado. */
  marcar: boolean;
}

export interface DocumentoComConferencia extends DocumentoAnexado {
  conferencia: LinhaDaConferencia[];
  aviso: string | null;
}

export interface VinculoDoDocumento {
  tipo?: TipoDeDocumento;
  grupo_id?: number;
  contrato_id?: number;
  oportunidade_id?: number;
  criar_contrato?: boolean;
  desvincular?: boolean;
}

/** Um campo devido e vazio (18/10/2026): a mesma regra da Integralidade do cadastro, nos dois cortes. */
export type CadastroDaLacuna = "Oportunidade" | "Contrato" | "Encerramento" | "Cliente" | "Empresa" | "Contato";

export interface Lacuna {
  cadastro: CadastroDaLacuna;
  registro_id: number | null;
  registro: string;
  campo: string;
  /** O nome estável do campo no card: a tela destaca e leva até ele. */
  chave: string;
  obrigatorio: boolean;
  grupo_id: number | null;
  empresa_id: number | null;
  contrato_id: number | null;
}

// --- Parceiros (19/10/2026) -------------------------------------------------------------------------

export type EtapaDoParceiro = "Mapeado" | "Qualificado" | "Formalizado" | "Ativado" | "Produtivo" | "Estratégico" | "Dormente";

export interface ParceiroResumo {
  id: number;
  nome: string;
  tipo_pessoa: string;
  nivel: string;
  acordo: string;
  etapa: EtapaDoParceiro;
  socio_responsavel: string | null;
  indicacoes: number;
  abertas: number;
  fechadas: number;
  mrr: string;
  pontual: string;
  proximo_follow_up: string | null;
  proximo_follow_up_em: string | null;
}

export interface IndicacaoDoParceiro {
  oportunidade_id: number;
  nome: string;
  grupo: string | null;
  grupo_id: number;
  situacao: string;
  recebida_em: string | null;
  validada_em: string | null;
  recusada: string | null;
  vinculo_ate: string | null;
  mensal: string | null;
  anual: string | null;
  mrr: string;
}

export interface FeeDeParceiro {
  id: number;
  parceiro_id: number;
  parceiro: string;
  oportunidade_id: number;
  oportunidade: string;
  grupo: string | null;
  regra: string;
  competencia: string;
  base: string;
  calculado: string;
  valor_aprovado: string | null;
  situacao: string;
  decidido_por: string | null;
  decidido_em: string | null;
  pago_em: string | null;
  motivo: string | null;
}

export interface CadastroDoParceiro {
  nome: string;
  tipo_pessoa: string;
  documento: string | null;
  tipo: string | null;
  nivel: string;
  etapa_manual: string;
  acordo: string;
  contrato_assinado_em: string | null;
  regra_combinada: string | null;
  combinado_por: string | null;
  combinado_em: string | null;
  socio_responsavel: string | null;
  perfil_pedido: string | null;
  contato: string | null;
  observacao: string | null;
  proximo_follow_up: string | null;
  proximo_follow_up_em: string | null;
}

export interface FollowUpDoParceiro {
  id: number;
  feito_em: string;
  resultado: string;
  nota: string | null;
  registrado_por: string | null;
}

export interface ParceiroDetalhe extends CadastroDoParceiro {
  id: number;
  etapa: EtapaDoParceiro;
  textos_do_canal: string[];
  indicacoes: IndicacaoDoParceiro[];
  fees: FeeDeParceiro[];
  cadencia_meses: number;
  follow_ups: FollowUpDoParceiro[];
}

export type IndicadorDosParceiros = "ativos" | "indicacoes" | "conversao" | "mrr" | "sem_contrato" | "fees" | "sem_follow_up";

export interface IndicadoresDosParceiros {
  ativos: number;
  indicacoes: number;
  conversao: string | null;
  mrr: string;
  sem_contrato: number;
  fees: string;
  fees_quantos: number;
  sem_follow_up: number;
  follow_up_atrasado: number;
  explicacoes: Record<IndicadorDosParceiros, string>;
}

export interface ItemDaComposicaoDosParceiros {
  parceiro: string;
  detalhe: string;
  valor: string;
  referencia: string | null;
}

export interface TextoSemParceiro {
  texto: string;
  tipo_canal: string;
  oportunidades: number;
  sugestao_id: number | null;
}

export interface OportunidadeParaIndicar {
  id: number;
  nome: string;
  grupo: string | null;
  situacao: string;
  canal: string | null;
  parceiro: string | null;
}

export interface AlertaDaIndicacao {
  tipo: "ja_cliente" | "em_negociacao" | "outro_parceiro";
  motivo_sugerido: string;
  texto: string;
}

export interface IndicacaoRegistrada {
  empresa_id?: number | null;
  empresa_nova?: { nome: string; cnpj?: string | null } | null;
  servico: string;
  recebida_em?: string | null;
  contato_nome?: string | null;
  contato_meio?: string | null;
  autorizado_pelo_cliente: boolean;
}

export interface RelatorioDoParceiro {
  parceiro_id: number;
  parceiro: string;
  contato: string | null;
  mes: string;
  emitido_em: string;
  responsavel: string | null;
  indicacoes: number;
  novas_no_mes: number;
  viraram_cliente: number;
  fee_pago_no_mes: string;
  linhas: { empresa: string; indicada_em: string | null; etapa: string; proximo_passo: string | null; servico_contratado: string | null }[];
  fees: { empresa: string; competencia: string; valor: string; situacao: string }[];
}

/** O que o painel "Ver composição" mostrava, para exportar em Excel ou PDF (08/12/2026). Tudo em texto, como a
 * tela mostra: o servidor reconhece dinheiro, percentual, número e data. */
export interface TabelaExportada {
  titulo?: string | null;
  cabecalho: string[];
  linhas: string[][];
  rodape: string[][];
  /** O cliente (grupo) de cada linha, quando a tela sabe: o servidor põe Cliente (razão social) e CNPJ no começo. */
  grupos?: (number | null)[];
}

export interface ComposicaoExportada {
  titulo: string;
  subtitulo?: string | null;
  /** As linhas do card: o nome do indicador, o número e as linhas de apoio. */
  card: string[];
  /** As frases do painel fora das tabelas. */
  textos: string[];
  tabelas: TabelaExportada[];
}

/** A carteira ativa por regime tributário (Saúde da carteira, 08/12/2026). */
export interface LinhaDoRegime {
  regime: string;
  clientes: number;
  pct_clientes: string;
  cnpjs: number;
  mrr: string;
  pct_mrr: string;
}

export interface ClienteDoRegime {
  grupo_id: number;
  grupo: string;
  regime: string;
  outros_regimes: string[];
  cnpjs: number;
  mrr: string;
}

export interface RegimesDaCarteira {
  mrr: string;
  clientes: number;
  cnpjs: number;
  clientes_em_mais_de_um_regime: number;
  linhas: LinhaDoRegime[];
  itens: ClienteDoRegime[];
}
