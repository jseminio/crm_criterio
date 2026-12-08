/** Classificação da carteira (Etapa 3): classe, Score, alerta e eixo de ação por grupo, e o ISC.
 *
 * Somente leitura. Os números vêm do snapshot mais recente carregado da planilha de saúde da
 * carteira e são recalculados no CRM. Estado nunca só por cor: classe, alerta e cobrança têm texto.
 */

import { Fragment, useRef, useState } from "react";
import { api, ErroDaApi } from "../api/cliente";
import type { AnaliseDaCarteira, ClassificacaoDaCarteira, ClienteNovo, FaixaDeClasse, ItemDaCarteira, Listas, RentabilidadeDoGrupo } from "../api/tipos";
import { AbaDeParametros } from "../componentes/AbaDeParametros";
import { AvaliacaoDeNotas } from "../componentes/AvaliacaoDeNotas";
import { FaixaDoPeriodo } from "../componentes/FaixaDoPeriodo";
import { JanelaDeRentabilidade } from "../componentes/JanelaDeRentabilidade";
import { ThOrdenavel, ordenar, usarOrdenacao } from "../componentes/Ordenacao";
import { Recolhivel } from "../componentes/Recolhivel";
import { Carregando, Erro, VazioPorFiltro, VazioSemDados } from "../componentes/estados";
import { cnpj, data, defasagem, dinheiro, fracaoEmPercentual } from "../formato";
import { TabelaDeComposicao } from "../componentes/TabelaDeComposicao";
import { usarDados } from "../usarDados";
import { RevisaoMensal } from "./RevisaoMensal";
import { LinkDeArquivo } from "../componentes/LinkDeArquivo";
import { usarAcesso } from "../entrada";
import { BotaoDeComposicao, Explicavel } from "../componentes/Indicador";
import { NrrNoAno } from "../componentes/NrrNoAno";
import { RegimesDaCarteira } from "../componentes/RegimesDaCarteira";
import { LinkDoGrupo } from "../componentes/AberturaDeCard";

interface ColunaExtra {
  titulo: string;
  valor: (i: ItemDaCarteira) => string | number;
  mostrar?: (i: ItemDaCarteira) => string;
  numerico?: boolean;
}

/** A lista de grupos que compõe um número da Saúde da carteira (10/10/2026). `peso` mostra a participação na
 * receita, que é como o ISC pondera; `fora` são os grupos que não entram na conta, à parte. */
function GruposDaConta({ itens, fora = [], peso = false, extra }: {
  itens: ItemDaCarteira[]; fora?: ItemDaCarteira[]; peso?: boolean;
  extra?: ColunaExtra | ColunaExtra[];
}) {
  const extras = extra === undefined ? [] : Array.isArray(extra) ? extra : [extra];
  const total = itens.reduce((t, i) => t + Number(i.receita_mensal), 0);
  const ordenados = [...itens].sort((a, b) => Number(b.receita_mensal) - Number(a.receita_mensal));
  const pct = (i: ItemDaCarteira) => (total ? (Number(i.receita_mensal) / total) * 100 : null);
  const tabela = (lista: ItemDaCarteira[], rotulo: string, comTotal: boolean) => (
    <TabelaDeComposicao rotulo={rotulo} linhas={lista} chave={(i) => i.grupo_id}
      colunas={[
        { titulo: "Grupo", valor: (i) => i.grupo_nome, mostrar: (i) => <LinkDoGrupo grupoId={i.grupo_id} nome={i.grupo_nome} /> },
        { titulo: "Classe", valor: (i) => i.classe_efetiva },
        { titulo: "Semáforo", valor: (i) => i.semaforo },
        ...extras.map((x) => ({ titulo: x.titulo, valor: (i: ItemDaCarteira) => x.valor(i), numerico: x.numerico,
          mostrar: x.mostrar })),
        { titulo: "Receita mensal", valor: (i) => Number(i.receita_mensal), mostrar: (i) => dinheiro(i.receita_mensal), numerico: true },
        ...(peso ? [{ titulo: "Peso", valor: pct, numerico: true,
          mostrar: (i: ItemDaCarteira) => { const p = pct(i); return p === null ? "—" : `${um1(String(p))}%`; } }] : []),
      ]}
      rodape={comTotal && (
        <tr className="composicao-total"><td>Total · {lista.length} grupo{lista.length === 1 ? "" : "s"}</td><td /><td />{extras.map((x) => <td key={x.titulo} />)}
          <td className="tabela-numero">{dinheiro(total)}</td>{peso && <td className="tabela-numero">100%</td>}</tr>
      )} />
  );
  return (
    <>
      {tabela(ordenados, "Grupos na conta", true)}
      {fora.length > 0 && (<><h3 className="numero-rotulo">Ficaram fora da conta ({fora.length})</h3>{tabela(fora, "Fora da conta", false)}</>)}
    </>
  );
}

const decimais = (v: string, n: number) =>
  Number(v).toLocaleString("pt-BR", { minimumFractionDigits: n, maximumFractionDigits: n });
const um = (v: string) => decimais(v, 2);
const um1 = (v: string) => decimais(v, 1);
const ALERTA: Record<string, string> = { "⚠": "⚠ Risco de churn", "⚑": "⚑ Saída a organizar" };
const PRIORIDADE = ["Cobrança", "Reter já", "Reter / vigiar", "Saída organizada", "Sem urgência"];
const EIXO_COBRANCA = "Cobrança — sem tratamento preferencial";
/** Filtro a mais no campo "Eixo de ação": não é um eixo, o grupo continua no seu. */
const REVISAO_DE_HONORARIOS = "Revisão de honorários";
const ABAS_DO_PERIODO = 6;
/** Cliente novo responde também a aba Saúde (semáforo e churn). */
const ABAS_DO_NOVO = 7;

function BotaoAvaliar({
  item, comPeriodo, aoClicar, total = ABAS_DO_PERIODO,
}: { item: ItemDaCarteira | ClienteNovo; comPeriodo: boolean; aoClicar: () => void; total?: number }) {
  if (!comPeriodo) {
    return <button type="button" className="botao botao-secundario" onClick={aoClicar}>Avaliar</button>;
  }
  const feitas = item.rascunho?.preenchidas.length ?? 0;
  // Cor e texto juntos: a regra do PAD-002 não deixa o estado só na cor.
  const [classe, texto] = feitas >= total
    ? ["avaliar-ok", "Avaliar ✓ completo"]
    : feitas === 0 ? ["avaliar-vazio", "Avaliar · vazio"] : ["avaliar-parcial", `Avaliar · ${feitas} de ${total}`];
  return <button type="button" className={`botao avaliar-status ${classe}`} onClick={aoClicar}>{texto}</button>;
}

/** O valor em contrato; sem contrato com mensalidade no CRM, a receita da leitura (da planilha). */
const receitaPraticada = (i: ItemDaCarteira) => i.receita_em_contrato ?? i.receita_mensal;

function OrigemDaReceita({ contratos }: { contratos: number | undefined }) {
  return (
    <span className="celula-fonte">
      {contratos ? `${contratos} contrato${contratos > 1 ? "s" : ""}` : "sem contrato no CRM: valor da planilha"}
    </span>
  );
}
const SEMAFORO_ROTULO: Record<number, string> = { 1: "Controlada", 2: "Atenção", 3: "Crítico" };
const COR_DA_CLASSE: Record<string, string> = { A: "#2e7d5b", B: "#2e5496", C: "#b8860b" };

function classeDaDefasagem(r: RentabilidadeDoGrupo | null | undefined): string {
  if (!r || r.defasagem === null) return "";
  if (r.revisao_de_honorarios) return "texto-revisao";
  return Number(r.defasagem) >= 0 ? "texto-acima" : "texto-abaixo";
}

const LEGENDA_DOS_EIXOS: { nome: string; quando: string; significa: string }[] = [
  {
    nome: "Cobrança — sem tratamento preferencial",
    quando: "Adimplência ≤ 2 ($$$). Vence qualquer outro eixo.",
    significa: "Conversa de cobrança (renegociação, corte). Enquanto não pagar, o cliente não recebe tratamento preferencial, mesmo sendo A ou B.",
  },
  {
    nome: "Reter já (crítico)",
    quando: "Classe A com alerta de churn ⚠ (churn ≥ 4).",
    significa: "Há muito a salvar: conversa de retenção imediata (sponsor, diagnóstico, plano).",
  },
  {
    nome: "Reter / vigiar",
    quando: "Classe B com alerta de churn ⚠ (churn ≥ 4).",
    significa: "Risco de saída em cliente que vale segurar: acompanhar de perto e conduzir a retenção.",
  },
  {
    nome: "Saída organizada",
    quando: "Classe C com alerta ⚑ (churn ≥ 4).",
    significa: "Churn alto aqui não é emergência: preparar uma saída ordenada, sem gastar esforço de retenção.",
  },
  {
    nome: "Sem urgência de churn",
    quando: "Nenhum dos casos acima.",
    significa: "Nenhuma ação extra agora; segue a rotina e a revisão mensal do ISC.",
  },
];

const rank = (eixo: string) => {
  const i = PRIORIDADE.findIndex((p) => eixo.startsWith(p));
  return i === -1 ? PRIORIDADE.length : i;
};

const CX = 200, CY = 195, R = 170;
const ponto = (valor: number) => {
  const a = ((180 - valor * 1.8) * Math.PI) / 180;
  return `${(CX + R * Math.cos(a)).toFixed(1)} ${(CY - R * Math.sin(a)).toFixed(1)}`;
};
const arco = (de: number, ate: number) => `M ${ponto(de)} A ${R} ${R} 0 0 1 ${ponto(ate)}`;

function Medidor({ valor, zona }: { valor: string; zona: string }) {
  const v = Math.max(0, Math.min(100, Number(valor)));
  return (
    <div className="isc-medidor">
      <svg viewBox="0 0 400 215" role="img" aria-label={`ISC ${um1(valor)} de 100, zona ${zona}`}>
        <path d={arco(0, 35)} className="isc-arco isc-arco-critica" />
        <path d={arco(35, 65)} className="isc-arco isc-arco-atencao" />
        <path d={arco(65, 100)} className="isc-arco isc-arco-saudavel" />
        <g transform={`rotate(${(v * 1.8 - 90).toFixed(1)} ${CX} ${CY})`} className="isc-ponteiro">
          <polygon points="193,8 207,8 200,36" />
          <rect x="198" y="36" width="4" height="46" />
        </g>
      </svg>
      <div className="isc-centro">
        <b>{um1(valor)}</b>
        <small>de 100</small>
        <span className="isc-zona">ZONA DE {zona.toUpperCase()}</span>
      </div>
      <div className="isc-faixas">
        <span>CRÍTICO 0–35</span><span>ATENÇÃO 35–65</span><span>SAUDÁVEL 65–100</span>
      </div>
    </div>
  );
}

function Componente({ nome, valor, legenda, cor, explicacao, composicao }: {
  nome: string; valor: string; legenda: string; cor: string; explicacao: string;
  composicao: () => React.ReactNode;
}) {
  return (
    <div className="isc-componente">
      <h4>
        <Explicavel texto={explicacao}>{nome}</Explicavel>
        <BotaoDeComposicao rotulo="ver" composicao={{ titulo: `Componente ${nome} do ISC`, subtitulo: "Grupos ponderados pela receita", conteudo: composicao }} />
      </h4>
      <div className="isc-numero">{um1(valor)} <small>/100</small></div>
      <div className="isc-trilho" aria-hidden="true"><div style={{ width: `${Math.min(100, Number(valor))}%`, background: cor }} /></div>
      <p>{legenda}</p>
    </div>
  );
}

function DistribuicaoNoHero({ faixas, itens }: { faixas: FaixaDeClasse[]; itens: ItemDaCarteira[] }) {
  return (
    <div className="hero-distribuicao">
      <div className="isc-rotulo">
        <Explicavel texto="Quantos grupos estão em cada classe (A, B, C) e o percentual do total, contra a faixa da meta de cada classe.">
          DISTRIBUIÇÃO
        </Explicavel>
      </div>
      <div className="hero-distribuicao-linhas">
        {faixas.map((f) => (
          <div key={f.classe} className="distribuicao-linha distribuicao-linha-hero">
            <div className="distribuicao-cab">
              <b>{f.classe}</b>
              <span>
                {f.unidades} · {um1(f.percentual)}%
                <BotaoDeComposicao rotulo="ver" composicao={{
                  titulo: `Classe ${f.classe}`, subtitulo: "Os grupos desta classe", quantos: f.unidades,
                  conteudo: () => <GruposDaConta itens={itens.filter((i) => i.classe === f.classe)} />,
                }} />
              </span>
            </div>
            <div className="isc-trilho isc-trilho-hero" aria-hidden="true">
              <div style={{ width: `${Math.min(100, Number(f.percentual))}%`, background: COR_DA_CLASSE[f.classe] ?? "#666" }} />
            </div>
            <small className={f.dentro_da_meta ? "distribuicao-dentro-hero" : "distribuicao-fora-hero"}>
              {f.dentro_da_meta ? "dentro da meta" : "fora da meta"} (meta {f.minimo}–{f.maximo}%)
            </small>
          </div>
        ))}
      </div>
    </div>
  );
}

function AnaliseDaIA() {
  const { dados, carregando, erro, recarregar } = usarDados<AnaliseDaCarteira | null>(
    () => api.analiseDaCarteira(), [],
  );
  const [autor, definirAutor] = useState("");
  const [gerando, definirGerando] = useState(false);
  const [erroDeGeracao, definirErroDeGeracao] = useState<string | null>(null);

  const gerar = async () => {
    definirGerando(true);
    definirErroDeGeracao(null);
    try {
      await api.gerarAnaliseDaCarteira(autor.trim());
      recarregar();
    } catch (falha) {
      definirErroDeGeracao(falha instanceof ErroDaApi ? falha.message : "Falha ao gerar a análise.");
    } finally {
      definirGerando(false);
    }
  };

  return (
    <section className="ia-analise" aria-label="Análise da IA sobre a carteira">
      <div className="ia-analise-cab">
        <span className="ia-analise-titulo">Análise da IA · situação de hoje</span>
        <span className="ia-analise-acao">
          <label className="campo-rotulo" htmlFor="ia-autor">Quem está gerando</label>
          <input id="ia-autor" className="entrada ia-analise-autor" value={autor}
            onChange={(e) => definirAutor(e.target.value)} placeholder="Eduardo Luiz" />
          <button type="button" className="ia-analise-botao" disabled={gerando || autor.trim().length < 2} onClick={gerar}>
            {gerando ? "Gerando…" : dados ? "Gerar de novo" : "Gerar análise"}
          </button>
        </span>
      </div>
      {carregando && !dados && <p className="numero-nota">Carregando…</p>}
      {erro && <p className="numero-nota">{erro}</p>}
      {erroDeGeracao && <p role="alert" className="ia-analise-erro">{erroDeGeracao}</p>}
      {dados ? (
        <>
          <p>{dados.texto}</p>
          <p className="ia-analise-meta">
            Gerada em {new Date(dados.gerada_em).toLocaleString("pt-BR")} por {dados.gerada_por}
          </p>
        </>
      ) : (
        !carregando && <p className="numero-nota">Nenhuma análise gerada ainda. Informe seu nome e clique em &quot;Gerar análise&quot;.</p>
      )}
    </section>
  );
}

export function Carteira({ listas }: { listas: Listas | null }) {
  const { pode } = usarAcesso();
  const { dados, carregando, erro, recarregar } = usarDados<ClassificacaoDaCarteira>(() => api.classificacaoDaCarteira(), []);
  // O eixo efetivo é o do campo "Eixo de ação", a não ser que o chip de inadimplentes esteja
  // ligado (aí ele manda, mas sem apagar o que estava no campo — desligar o chip volta pra ele).
  const [eixoManual, definirEixoManual] = useState("");
  const [somenteInadimplentes, definirSomenteInadimplentes] = useState(false);
  const eixo = somenteInadimplentes ? EIXO_COBRANCA : eixoManual;
  const [semaforoFiltro, definirSemaforoFiltro] = useState<number | null>(null);
  const { ordenacao, alternar: alternarOrdenacao } = usarOrdenacao();
  const [avaliando, definirAvaliando] = useState<ItemDaCarteira | ClienteNovo | null>(null);
  const [abertos, definirAbertos] = useState<Set<number>>(new Set());
  const alternar = (id: number) =>
    definirAbertos((antes) => {
      const novo = new Set(antes);
      if (!novo.delete(id)) novo.add(id);
      return novo;
    });

  const listaRef = useRef<HTMLDivElement>(null);
  // Entre o chip e a lista tem ISC, análise da IA e revisão mensal — sem isto o filtro aplica,
  // mas o resultado fica fora da tela e parece que o clique não fez nada.
  const irParaALista = () => listaRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });

  const filtrarInadimplentes = () => {
    // Alterna como o semáforo: clicar de novo desliga. Sem isso, "aria-pressed" ficaria preso em
    // true e o clique repetido pareceria não fazer nada.
    definirSomenteInadimplentes((atual) => !atual);
    // Sem isto, um semáforo ainda ligado de um clique anterior soma com este filtro (E, não OU)
    // e a lista pode ficar vazia mesmo tendo grupo inadimplente — parece que o clique não fez nada.
    definirSemaforoFiltro(null);
    irParaALista();
  };

  if (carregando && !dados) return <Carregando rotulo="Carregando a classificação" />;
  if (erro) return <Erro mensagem={erro} aoTentarDeNovo={recarregar} />;
  if (!dados) return null;
  const novos = dados.novos ?? [];
  if (dados.itens.length === 0 && novos.length === 0)
    return (
      <VazioSemDados
        titulo="Nenhuma classificação carregada"
        explicacao="Carregue a planilha de saúde da carteira com scripts/importar_classificacao.py; o ensaio mostra o que será gravado."
      />
    );

  const eixos = Array.from(new Set(dados.itens.map((i) => i.eixo_de_acao))).sort((a, b) => rank(a) - rank(b));
  const emRevisao = dados.itens.filter((i) => i.rentabilidade_do_grupo?.revisao_de_honorarios).length;
  const noEixo = (i: ItemDaCarteira) =>
    !eixo || (eixo === REVISAO_DE_HONORARIOS ? !!i.rentabilidade_do_grupo?.revisao_de_honorarios : i.eixo_de_acao === eixo);
  const itensDoEixo = dados.itens
    .filter((i) => noEixo(i) && (semaforoFiltro === null || i.semaforo === semaforoFiltro))
    .sort((a, b) => rank(a.eixo_de_acao) - rank(b.eixo_de_acao) || Number(b.receita_mensal) - Number(a.receita_mensal));
  const porSemaforo = { 1: 0, 2: 0, 3: 0 } as Record<number, number>;
  for (const i of dados.itens) porSemaforo[i.semaforo] = (porSemaforo[i.semaforo] ?? 0) + 1;
  const alternarSemaforo = (s: number) => {
    definirSemaforoFiltro((atual) => (atual === s ? null : s));
    // Desliga só o chip de inadimplentes (mesmo raciocínio do lado de lá). O eixo escolhido no
    // campo "Eixo de ação" abaixo não é tocado — esse continua combinando de propósito.
    definirSomenteInadimplentes(false);
    irParaALista();
  };
  const itens = ordenar(itensDoEixo, ordenacao, {
    grupo: (i) => i.grupo_nome,
    receita: (i) => Number(receitaPraticada(i)),
    calculada: (i) => (i.rentabilidade_do_grupo ? Number(i.rentabilidade_do_grupo.honorario_calculado) : null),
    defasagem: (i) => (i.rentabilidade_do_grupo?.defasagem != null ? Number(i.rentabilidade_do_grupo.defasagem) : null),
    margem: (i) => (i.rentabilidade_do_grupo?.margem != null ? Number(i.rentabilidade_do_grupo.margem) : null),
    score: (i) => Number(i.score),
    rentabilidade: (i) => Number(i.notas.rentabilidade_planilha),
    classe: (i) => i.classe_efetiva,
    alerta: (i) => i.alerta_de_churn,
    churn: (i) => i.churn,
    eixo: (i) => i.eixo_de_acao,
  });
  const { isc } = dados;
  const travados = dados.itens.filter((i) => i.em_cobranca);
  const receitaTotal = Number(dados.retrato?.receita_total ?? 0);
  // Cliente novo não tem eixo nem semáforo ainda: aparece em "Todos" e, se couber, em "Revisão de honorários".
  const novosVisiveis = novos.filter((n) =>
    semaforoFiltro === null && (!eixo || (eixo === REVISAO_DE_HONORARIOS && !!n.rentabilidade_do_grupo?.revisao_de_honorarios)));
  const emRevisaoComNovos = emRevisao + novos.filter((n) => n.rentabilidade_do_grupo?.revisao_de_honorarios).length;

  return (
    <section className="carteira" aria-label="Classificação da carteira">
      {dados.retrato && (
        <div className="retrato-faixa">
          <div className="retrato-chip"><b>{dados.retrato.unidades}</b>
            <small>
              <Explicavel texto="Grupos classificados na leitura de referência; cliente individual conta como um grupo de uma empresa.">
                unidades (grupos + individuais)
              </Explicavel>
              <BotaoDeComposicao rotulo="ver" composicao={{
                titulo: "Unidades da carteira", subtitulo: "Os grupos classificados", quantos: dados.itens.length,
                conteudo: () => <GruposDaConta itens={dados.itens} />,
              }} />
            </small>
          </div>
          <div className="retrato-chip"><b>{dinheiro(dados.retrato.receita_total)}</b>
            <small>
              <Explicavel texto="Soma da receita mensal dos grupos classificados, como está na leitura da carteira.">receita mensal recorrente</Explicavel>
              <BotaoDeComposicao rotulo="ver" composicao={{
                titulo: "Receita mensal recorrente", subtitulo: "Por grupo, da maior para a menor", quantos: dados.itens.length,
                conteudo: () => <GruposDaConta itens={dados.itens} peso />,
              }} />
            </small>
          </div>
          <div className="retrato-celula">
            <button
              type="button"
              className={`retrato-chip retrato-chip-trav${somenteInadimplentes ? " retrato-chip-ativo" : ""}`}
              onClick={filtrarInadimplentes}
              aria-pressed={somenteInadimplentes}
              aria-label={`${dados.retrato.grupos_travados} grupos inadimplentes, ${um1(dados.retrato.percentual_travado)}% da receita travada — clique para ver quais`}
              title="Grupos com a nota de adimplência na trava (em cobrança); o percentual é a receita deles sobre a receita total. Clique para filtrar a lista."
            >
              <span className="retrato-cifrao" aria-hidden="true">$$$</span>
              <b>{dados.retrato.grupos_travados}</b>
              <small>
                grupos inadimplentes (clique para ver quais)
                <br />
                {um1(dados.retrato.percentual_travado)}% da receita travada
              </small>
            </button>
            <BotaoDeComposicao rotulo="ver" composicao={{
              titulo: "$$$ Grupos inadimplentes",
              subtitulo: "Nota de adimplência na trava; a % é sobre a receita mensal recorrente da carteira",
              quantos: travados.length,
              conteudo: () => (
                <GruposDaConta itens={travados} extra={[
                  { titulo: "Adimplência", valor: (i) => Number(i.notas.adimplencia), mostrar: (i) => um1(i.notas.adimplencia), numerico: true },
                  { titulo: "% da receita", numerico: true,
                    valor: (i) => (receitaTotal ? (Number(i.receita_mensal) / receitaTotal) * 100 : 0),
                    mostrar: (i) => (receitaTotal ? `${um1(String((Number(i.receita_mensal) / receitaTotal) * 100))}%` : "—") },
                ]} />
              ),
            }} />
          </div>
          <NrrNoAno />
          <div className="retrato-chip retrato-semaforo">
            <small className="retrato-semaforo-rotulo">
              <Explicavel texto="Saúde operacional de cada grupo: 1 em dia, 2 atenção, 3 crítico. Clique num número para filtrar a lista.">
                Semáforo
              </Explicavel>{" "}(clique para filtrar)
            </small>
            <div className="retrato-semaforo-itens">
              {([1, 2, 3] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  aria-pressed={semaforoFiltro === s}
                  aria-label={`Semáforo ${s} — ${SEMAFORO_ROTULO[s]}: ${porSemaforo[s]} grupo${porSemaforo[s] === 1 ? "" : "s"}`}
                  className={`retrato-semaforo-item retrato-semaforo-${s}${semaforoFiltro === s ? " retrato-semaforo-ativo" : ""}`}
                  onClick={() => alternarSemaforo(s)}
                >
                  <b>{s}</b>
                  <small>{porSemaforo[s]}</small>
                </button>
              ))}
            </div>
            <div className="retrato-semaforo-ver">
              {([1, 2, 3] as const).map((s) => (
                <BotaoDeComposicao key={s} rotulo={`ver ${s}`} composicao={{
                  titulo: `Semáforo ${s} — ${SEMAFORO_ROTULO[s]}`, subtitulo: "Os grupos deste nível, da maior receita para a menor",
                  conteudo: () => <GruposDaConta peso itens={dados.itens.filter((i) => i.semaforo === s)} />,
                }} />
              ))}
            </div>
          </div>
        </div>
      )}

      <AnaliseDaIA />
      <RevisaoMensal />
      <RegimesDaCarteira />

      {isc && (
        <>
          <section className="isc-hero" aria-label="Índice de saúde da carteira">
            <div>
              <div className="isc-rotulo">ÍNDICE DE SAÚDE DA CARTEIRA</div>
              <div className="isc-titulo">
                <Explicavel texto="Índice 0–100: média dos valores de classe, semáforo e churn de cada grupo, ponderada pela receita, com os pesos dos Parâmetros. Grupo sem nota de churn fica fora.">
                  ISC
                </Explicavel>
                <BotaoDeComposicao rotulo="ver composição" composicao={{
                  titulo: "Índice de saúde da carteira", subtitulo: "Os grupos e o peso de cada um (receita)",
                  conteudo: () => (
                    <GruposDaConta peso itens={dados.itens.filter((i) => i.churn !== null && Number(i.receita_mensal) > 0)}
                      fora={dados.itens.filter((i) => i.churn === null || Number(i.receita_mensal) <= 0)}
                      extra={{ titulo: "Churn", valor: (i) => (i.churn === null ? "sem nota" : String(i.churn)) }} />
                  ),
                }} />
              </div>
              <p>Indicador único 0–100 · revisão mensal</p>
              <p>Base: classe + semáforo + churn, ponderados por receita</p>
              <p className="isc-ref">Referência {data(dados.referencia)} · parâmetros {dados.versao_dos_parametros}</p>
            </div>
            <Medidor valor={isc.valor} zona={isc.zona} />
            {dados.distribuicao_por_classe.length > 0 && <DistribuicaoNoHero faixas={dados.distribuicao_por_classe} itens={dados.itens} />}
          </section>

          <div className="isc-componentes">
            <Componente nome="Classe" valor={isc.componente_classe} cor="#2e5496"
              legenda={`${Object.entries(dados.por_classe).map(([c, n]) => `${c} ${n}`).join(" · ")}, ponderado por receita`}
              explicacao="O valor da classe de cada grupo (Parâmetros), ponderado pela receita."
              composicao={() => <GruposDaConta peso itens={dados.itens.filter((i) => i.churn !== null && Number(i.receita_mensal) > 0)} />} />
            <Componente nome="Semáforo" valor={isc.componente_semaforo} cor="#b8860b" legenda="Saúde operacional (pior = 3, melhor = 1)"
              explicacao="O valor do semáforo de cada grupo (Parâmetros), ponderado pela receita."
              composicao={() => <GruposDaConta peso itens={dados.itens.filter((i) => i.churn !== null && Number(i.receita_mensal) > 0)} />} />
            <Componente nome="Churn" valor={isc.componente_churn} cor="#2e7d5b" legenda="Risco de saída ponderado por receita"
              explicacao="O valor da nota de churn de cada grupo (Parâmetros), ponderado pela receita."
              composicao={() => <GruposDaConta peso itens={dados.itens.filter((i) => i.churn !== null && Number(i.receita_mensal) > 0)} extra={{ titulo: "Churn", valor: (i) => String(i.churn) }} />} />
          </div>
        </>
      )}

      <FaixaDoPeriodo periodo={dados.periodo ?? null} janela={dados.janela ?? null} aoMudar={recarregar} />

      <div className="carteira-filtro" ref={listaRef}>
        <label className="campo">
          <span className="campo-rotulo">Eixo de ação</span>
          <select
            className="selecao"
            value={eixo}
            onChange={(e) => { definirEixoManual(e.target.value); definirSomenteInadimplentes(false); }}
          >
            <option value="">Todos</option>
            {eixos.map((e) => <option key={e} value={e}>{e}</option>)}
            <option value={REVISAO_DE_HONORARIOS}>{REVISAO_DE_HONORARIOS} ({emRevisaoComNovos})</option>
          </select>
        </label>
        <div className="carteira-ferramentas" style={{ marginLeft: "auto" }}>
          {pode("carteira.exportar") && <LinkDeArquivo
            className="botao botao-secundario"
            href="/api/carteira/exportar"
            title="Baixa o histórico completo da carteira em Excel, com fórmula viva de Score e Classe, para conferência"
          >
            Exportar para conferência
          </LinkDeArquivo>}
          <Recolhivel titulo="Parâmetros de cálculo" resumo="janela de rentabilidade, pesos do Score, cortes e a matriz de horas por Porte">
            <JanelaDeRentabilidade
              key={dados.periodo?.id ?? "sem-periodo"}
              periodo={dados.periodo ?? null} janela={dados.janela ?? null} aoMudar={recarregar}
            />
            <AbaDeParametros />
          </Recolhivel>
        </div>
      </div>


      {itens.length === 0 && novosVisiveis.length === 0 ? (
        <VazioPorFiltro aoLimpar={() => { definirEixoManual(""); definirSomenteInadimplentes(false); definirSemaforoFiltro(null); }} />
      ) : (
        <div className="tabela-rolagem">
        <table className="tabela" aria-label="Grupos classificados">
          <thead>
            <tr>
              <ThOrdenavel coluna="grupo" ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Grupo</ThOrdenavel>
              <ThOrdenavel coluna="receita" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>
                Receita praticada <span className="carteira-remissao">valor em contrato</span>
              </ThOrdenavel>
              <ThOrdenavel coluna="calculada" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>
                Receita calculada <span className="carteira-remissao">alvo {fracaoEmPercentual(dados.janela?.margem_alvo, 0)}</span>
              </ThOrdenavel>
              <ThOrdenavel coluna="defasagem" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Defasagem</ThOrdenavel>
              <ThOrdenavel coluna="margem" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Margem</ThOrdenavel>
              <ThOrdenavel coluna="score" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Score</ThOrdenavel>
              <ThOrdenavel coluna="rentabilidade" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Rentabilidade</ThOrdenavel>
              <ThOrdenavel coluna="classe" ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Classe</ThOrdenavel>
              <ThOrdenavel coluna="alerta" ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Alerta</ThOrdenavel>
              <ThOrdenavel coluna="churn" numerico ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>Churn</ThOrdenavel>
              <ThOrdenavel coluna="eixo" ordenacao={ordenacao} aoAlternar={alternarOrdenacao}>
                Eixo de ação <span className="carteira-remissao">Legenda do Eixo de Ação no rodapé</span>
              </ThOrdenavel>
              <th scope="col" />
            </tr>
          </thead>
          <tbody>
            {novosVisiveis.map((n) => {
              const r = n.rentabilidade_do_grupo;
              return (
                <tr key={`novo${n.grupo_id}`} className="carteira-novo">
                  <td className="carteira-grupo">
                    <span className="carteira-mais-vazio" aria-hidden="true" />
                    ▸ {n.grupo_nome} <span className="etiqueta etiqueta-andamento">novo</span>
                    <span className="celula-fonte">
                      {n.desde ? `cliente desde ${data(n.desde).slice(3)}, ` : ""}sem leitura anterior
                    </span>
                  </td>
                  <td className="tabela-numero">{dinheiro(n.receita_em_contrato)}<OrigemDaReceita contratos={n.contratos} /></td>
                  <td className="tabela-numero">{r ? dinheiro(r.honorario_calculado) : <span className="numero-nota">após porte e notas</span>}</td>
                  <td className={`tabela-numero ${classeDaDefasagem(r)}`}>
                    {r ? defasagem(r.defasagem) : "—"}
                    {r?.revisao_de_honorarios && " · revisão"}
                  </td>
                  <td className={`tabela-numero ${r?.revisao_de_honorarios ? "texto-revisao" : ""}`}>{fracaoEmPercentual(r?.margem)}</td>
                  <td className="tabela-numero">—<span className="celula-fonte">após o cálculo</span></td>
                  <td className="tabela-numero">—</td>
                  <td className="carteira-classe">—</td>
                  <td>—</td>
                  <td className="tabela-numero">—</td>
                  <td>—</td>
                  <td>
                    <BotaoAvaliar item={n} total={ABAS_DO_NOVO} comPeriodo={!!dados.periodo} aoClicar={() => definirAvaliando(n)} />
                  </td>
                </tr>
              );
            })}
            {itens.map((i) => {
              const aberto = abertos.has(i.grupo_id);
              return (
                <Fragment key={i.grupo_id}>
                  <tr>
                    <td className="carteira-grupo">
                      {i.empresas.length > 0 ? (
                        <button
                          type="button"
                          className="carteira-mais"
                          aria-expanded={aberto}
                          aria-label={`${aberto ? "Ocultar" : "Mostrar"} as empresas de ${i.grupo_nome}`}
                          onClick={() => alternar(i.grupo_id)}
                        >
                          {aberto ? "−" : "+"}
                        </button>
                      ) : (
                        <span className="carteira-mais-vazio" aria-hidden="true" />
                      )}
                      ▸ {i.grupo_nome}
                      {i.sem_contrato_ativo && <span className="numero-nota"> · sem contrato ativo hoje</span>}
                    </td>
                    <td className="tabela-numero">{dinheiro(receitaPraticada(i))}<OrigemDaReceita contratos={i.contratos} /></td>
                    <td className="tabela-numero">{i.rentabilidade_do_grupo ? dinheiro(i.rentabilidade_do_grupo.honorario_calculado) : <span className="numero-nota">sem porte</span>}</td>
                    <td className={`tabela-numero ${classeDaDefasagem(i.rentabilidade_do_grupo)}`}>
                      {i.rentabilidade_do_grupo ? defasagem(i.rentabilidade_do_grupo.defasagem) : "—"}
                      {i.rentabilidade_do_grupo?.revisao_de_honorarios && " · revisão"}
                    </td>
                    <td className={`tabela-numero ${i.rentabilidade_do_grupo?.revisao_de_honorarios ? "texto-revisao" : ""}`}>
                      {fracaoEmPercentual(i.rentabilidade_do_grupo?.margem)}
                    </td>
                    <td className="tabela-numero">{um(i.score)}</td>
                    <td className="tabela-numero">{um(i.notas.rentabilidade_planilha)}</td>
                    <td className="carteira-classe">{i.classe_efetiva}{i.em_cobranca ? " · $$$ cobrança" : ""}</td>
                    <td>{i.alerta_de_churn ? ALERTA[i.alerta_de_churn] ?? i.alerta_de_churn : "—"}</td>
                    <td className="tabela-numero">{i.churn ?? "—"}</td>
                    <td>{i.eixo_de_acao}</td>
                    <td>
                      <BotaoAvaliar item={i} comPeriodo={!!dados.periodo} aoClicar={() => definirAvaliando(i)} />
                    </td>
                  </tr>
                  {aberto &&
                    i.empresas.map((e) => (
                      <tr key={`e${e.id}`} className="carteira-empresa">
                        <td>• {e.razao_social}{e.cnpj ? <span className="numero-nota"> · {cnpj(e.cnpj)}</span> : null}</td>
                        <td className="tabela-numero">{e.mensalidade !== null ? dinheiro(e.mensalidade) : "—"}</td>
                        <td colSpan={10} />
                      </tr>
                    ))}
                </Fragment>
              );
            })}
          </tbody>
        </table>
        </div>
      )}
          <p className="carteira-legenda">
        ▸ grupo (consolidado) · + mostra as empresas do grupo · • empresa (CNPJ) · classe efetiva = letra + semáforo · ⚠ risco de churn em A/B · ⚑ saída a organizar em C ·
        $$$ adimplência ≤ 2 trava a classe, sem rebaixar
      </p>
      <details className="carteira-legenda-eixos" open>
        <summary>Legenda do eixo de ação (vale o primeiro que se aplica)</summary>
        <ol>
          {LEGENDA_DOS_EIXOS.map((e) => (
            <li key={e.nome}>
              <strong>{e.nome}:</strong> {e.quando} {e.significa}
            </li>
          ))}
        </ol>
      </details>
      <ul className="carteira-notas" aria-label="Observações sobre estes números">
        {dados.avisos.map((a) => <li key={a}>{a}</li>)}
      </ul>
      <details className="isc-como">
        <summary>Como é calculado</summary>
        <p>
          ISC = Classe × 33% + Semáforo × 33% + Churn × 34%, cada componente ponderado pela receita do grupo.
          Classe: A = 100, B = 60, C = 20. Semáforo: 1 = 100, 2 = 50, 3 = 0. Churn: 1 = 100, 2 = 80, 3 = 60, 4 = 20, 5 = 0.
          Zonas: crítica abaixo de 35, atenção de 35 a 65, saudável a partir de 65.
          Revisão mensal nos primeiros 6 a 12 meses; depois, trimestral.
        </p>
      </details>

      {avaliando && (
        <AvaliacaoDeNotas
          key={avaliando.grupo_id}
          grupoId={avaliando.grupo_id}
          grupoNome={avaliando.grupo_nome}
          notasAtuais={"notas" in avaliando ? avaliando.notas : null}
          novo={!("notas" in avaliando)}
          porteAtual={avaliando.porte}
          avaliacaoGravada={"avaliacao" in avaliando ? avaliando.avaliacao ?? null : null}
          rascunho={avaliando.rascunho ?? null}
          periodo={dados.periodo ?? null}
          portes={listas?.portes ?? []}
          aoFechar={() => definirAvaliando(null)}
          aoMudar={recarregar}
        />
      )}
    </section>
  );
}
