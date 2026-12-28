/** KPIs da liderança (amostra aprovada por Eduardo em 09/10/2026; churn no ano em 13/10/2026): os indicadores da planilha
 * "CRITÉRIO — KPIs de mercado", mês a mês, em MRR com 13 parcelas. Só o Administrador vê. Cada card diz o
 * que entrou na conta e, quando falta registro, o que falta — "sem dado" nunca vira zero. */

import { useState } from "react";
import { api } from "../api/cliente";
import type { CadastroDaLacuna, ItemDoKpi, KpiDaLideranca, KpisDaLideranca as Kpis } from "../api/tipos";
import { Indicador, type Tom } from "./Indicador";
import { TabelaDeComposicao } from "./TabelaDeComposicao";
import { data, dinheiro, percentual } from "../formato";
import { usarDados } from "../usarDados";
import { Carregando, Erro } from "./estados";
import { LinkDoGrupo, usarAberturaDeCard } from "./AberturaDeCard";
import { lacunaTemCard } from "../telas/CardDaLacuna";

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
  "novembro", "dezembro"];

interface Mes { valor: string; rotulo: string }

/** O mês a `distancia` meses de hoje, como "2026-10". */
function mesA(distancia: number, hoje: Date): Mes {
  const d = new Date(hoje.getFullYear(), hoje.getMonth() + distancia, 1);
  return { valor: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`, rotulo: `${MESES[d.getMonth()]} de ${d.getFullYear()}` };
}

/** Os últimos 12 meses, do atual para trás. */
export function ultimosMeses(hoje = new Date()): Mes[] {
  return Array.from({ length: 12 }, (_, i) => mesA(-i, hoje));
}

/** Os próximos 12 meses, a partir do seguinte ao atual: a previsão (28/12/2026). */
export function proximosMeses(hoje = new Date()): Mes[] {
  return Array.from({ length: 12 }, (_, i) => mesA(i + 1, hoje));
}

function valorDoKpi(k: KpiDaLideranca): string {
  if (k.valor === null) return "sem dado";
  return k.unidade === "R$" ? dinheiro(k.valor) : percentual(k.valor);
}

const texto = (v: string | number | null | undefined) => (v === null || v === undefined ? "—" : String(v));

function Detalhe({ k }: { k: KpiDaLideranca }) {
  const x = k.extras;
  const liquido = x.liquido !== null && x.liquido !== undefined && (
    <p className="campo-ajuda" style={{ margin: 0 }}>Líquido: <strong>{dinheiro(texto(x.liquido))}</strong></p>
  );
  if (k.chave === "mrr_novo") return liquido || null;
  if (k.chave === "ticket") {
    return (
      <div style={{ display: "grid", gap: "var(--e1)" }}>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          No mês: por grupo <strong>{dinheiro(texto(x.mes_por_grupo))}</strong> · por CNPJ{" "}
          <strong>{dinheiro(texto(x.mes_por_cnpj))}</strong> ({texto(x.mes_grupos)} grupo(s), {texto(x.mes_cnpjs)} CNPJ(s))
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          No ano: por grupo <strong>{dinheiro(texto(x.ano_por_grupo))}</strong> (mediana {dinheiro(texto(x.ano_mediana_por_grupo))}) ·
          por CNPJ <strong>{dinheiro(texto(x.ano_por_cnpj))}</strong> (mediana {dinheiro(texto(x.ano_mediana_por_cnpj))})
        </p>
      </div>
    );
  }
  if (k.chave === "upsell") {
    return (
      <div style={{ display: "grid", gap: "var(--e1)" }}>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Recorrente: <strong>{dinheiro(texto(x.recorrente))}</strong>/mês ({percentual(x.recorrente_pct as string | null)})
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Não recorrente: <strong>{dinheiro(texto(x.nao_recorrente))}</strong> ({percentual(x.nao_recorrente_pct as string | null)})
        </p>
      </div>
    );
  }
  if (k.chave === "consultoria") {
    return (
      <div style={{ display: "grid", gap: "var(--e1)" }}>
        {liquido}
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Cliente novo: <strong>{dinheiro(texto(x.novos))}</strong> ({texto(x.novos_qtd)})
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Já era cliente: <strong>{dinheiro(texto(x.clientes))}</strong> ({texto(x.clientes_qtd)})
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          No ano: <strong>{dinheiro(texto(x.ano))}</strong> ({texto(x.ano_qtd)} serviço(s))
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>Valor total do serviço, em bruto, sem dividir por 12.</p>
      </div>
    );
  }
  if (k.chave === "integralidade") {
    const cadastros = [["Oportunidade", "oportunidade"], ["Contrato", "contrato"], ["Encerramento", "encerramento"],
      ["Cliente", "cliente"], ["Empresa (CNPJ)", "empresa"], ["Contato", "contato"]] as const;
    const maior = Math.max(1, ...cadastros.map(([, c]) => Number(x[`passado_${c}`] ?? 0)));
    return (
      <div style={{ display: "grid", gap: "var(--e1)" }}>
        <ul className="integralidade-barras" aria-label="Passado: pendências por cadastro">
          {cadastros.map(([rotulo, chave]) => {
            const n = Number(x[`passado_${chave}`] ?? 0);
            return (
              <li key={chave}>
                <span>{rotulo}</span>
                <span className="integralidade-trilho" aria-hidden="true">
                  <span className="integralidade-barra" style={{ width: `${(n / maior) * 100}%` }} />
                </span>
                <span className="tabela-numero">{n}</span>
              </li>
            );
          })}
        </ul>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Barras: o que falta no Passado, por cadastro. Obrigatório vale 2, prioritário vale 1; "!" marca o obrigatório.
        </p>
      </div>
    );
  }
  if (k.chave === "churn_novos") {
    return (
      <div style={{ display: "grid", gap: "var(--e1)" }}>
        <p className="campo-ajuda" style={{ margin: 0 }}>
          Tempo médio como cliente: {x.tempo_medio_meses === null || x.tempo_medio_meses === undefined
            ? "—" : `${String(x.tempo_medio_meses).replace(".", ",")} meses`}
        </p>
        <p className="campo-ajuda" style={{ margin: 0 }}>Sinal de venda ou implantação, não de retenção.</p>
      </div>
    );
  }
  return null;
}

const TOM: Record<string, Tom> = {
  mrr_novo: "verde", consultoria: "rosa", ticket: "dourado", upsell: "violeta", churn: "vermelho", churn_novos: "vermelho", cobertura: "azul", integralidade: "marinho",
};
const NO_ANO = new Set(["churn", "churn_novos"]);

/** A lista que compõe o KPI: quem entra na conta primeiro, quem ficou fora (a base, os sem reunião) depois. */
function ComposicaoDoKpi({ k }: { k: KpiDaLideranca }) {
  const entram = k.itens.filter((i) => i.entra);
  const fora = k.itens.filter((i) => !i.entra);
  const comValor = k.itens.some((i) => Number(i.valor) > 0);
  // MRR novo e consultoria vendida trazem o líquido (28/12/2026): duas colunas, e o Excel e o PDF saem iguais à tela.
  const comLiquido = k.itens.some((i) => i.liquido !== null && i.liquido !== undefined);
  const totalDe = (itens: ItemDoKpi[]) => itens.reduce((t, i) => t + Number(i.valor), 0);
  const totalLiquido = (itens: ItemDoKpi[]) => itens.reduce((t, i) => t + Number(i.liquido ?? 0), 0);
  const tabela = (itens: ItemDoKpi[], rotulo: string) => (
    <TabelaDeComposicao rotulo={rotulo} linhas={itens} chave={(i, n) => `${i.grupo}-${n}`}
      colunas={[
        { titulo: "Cliente", valor: (i) => i.grupo, mostrar: (i) => <LinkDoGrupo grupoId={i.grupo_id} nome={i.grupo} /> },
        { titulo: "O quê", valor: (i) => i.detalhe },
        ...(comLiquido ? [{ titulo: "Valor líquido", valor: (i: ItemDoKpi) => (i.liquido ? Number(i.liquido) : null),
          mostrar: (i: ItemDoKpi) => (i.liquido ? dinheiro(i.liquido) : "—"), numerico: true }] : []),
        ...(comValor ? [{ titulo: comLiquido ? "Valor bruto" : "Valor", valor: (i: ItemDoKpi) => Number(i.valor), mostrar: (i: ItemDoKpi) => dinheiro(i.valor), numerico: true }] : []),
      ]}
      rodape={comValor && itens.length > 0 && itens.every((i) => i.entra) && (
        <tr className="composicao-total"><td>Total</td><td />
          {comLiquido && <td className="tabela-numero">{dinheiro(totalLiquido(itens))}</td>}
          <td className="tabela-numero">{dinheiro(totalDe(itens))}</td></tr>
      )} />
  );
  const secoes = [...new Set(k.itens.map((i) => i.secao).filter((x): x is string => !!x))];
  if (secoes.length > 0) {
    return (
      <>
        <p className="composicao-linha-resumo">
          {visoesDoChurn(k)
            ? visoesDoChurn(k)!.map((v) => <span key={v.rotulo}>{v.rotulo}: <strong>{v.valor}</strong> ({v.apoio}) · </span>)
            : <><strong>{valorDoKpi(k)}</strong> · </>}
          {k.resumo}
        </p>
        {secoes.map((secao) => {
          const itens = k.itens.filter((i) => i.secao === secao);
          return (
            <div key={secao}>
              <h3 className="numero-rotulo">{secao} ({itens.length})</h3>
              {tabela(itens, secao)}
            </div>
          );
        })}
        {entram.length === 0 && <p className="numero-estado">Nada entrou na conta no ano.</p>}
      </>
    );
  }
  return (
    <>
      <p className="composicao-linha-resumo"><strong>{valorDoKpi(k)}</strong> · {k.resumo}</p>
      {entram.length > 0 ? tabela(entram, "Entram na conta") : <p className="numero-estado">Nada entrou na conta no mês.</p>}
      {fora.length > 0 && (
        <>
          <h3 className="numero-rotulo">Ficaram fora da conta ({fora.length})</h3>
          {tabela(fora, "Ficaram fora da conta")}
        </>
      )}
    </>
  );
}

/** Duas visões no mesmo card (13/10/2026): o churn por grupos e por faturamento; a integralidade do cadastro,
 * o pendente e os obrigatórios em falta. */
function visoesDoChurn(k: KpiDaLideranca) {
  const x = k.extras;
  if (k.chave === "integralidade") {
    const consertadas = x.passado_consertadas;
    return [
      { rotulo: `Novos · desde ${data(String(x.corte))}`, valor: k.valor === null ? "—" : valorDoKpi(k),
        apoio: `${texto(x.novos_pendencias)} pendência(s) · ${texto(x.novos_obrigatorios)} obrigatória(s)` },
      { rotulo: "Passado · faltam", valor: texto(x.passado_pendencias),
        apoio: `${texto(x.passado_obrigatorios)} obrigatória(s) · já consertadas: ${consertadas === null || consertadas === undefined ? "—" : consertadas}` },
    ];
  }
  if (!NO_ANO.has(k.chave)) return undefined;
  return [
    { rotulo: "Por grupos", valor: valorDoKpi(k), apoio: `${texto(x.grupos_perdidos)} de ${texto(x.grupos)} grupos` },
    { rotulo: "Por faturamento", valor: x.faturamento_pct === null || x.faturamento_pct === undefined ? "sem dado" : percentual(String(x.faturamento_pct)),
      apoio: `${dinheiro(texto(x.mrr_perdido))} de ${dinheiro(texto(x.mrr_de_partida))}/mês` },
  ];
}

/** A lista para consertar aos poucos (15/10/2026): filtros por corte, cadastro, nível e responsável; um registro por
 * linha com tudo o que falta nele; "!" marca o obrigatório (estado nunca só por cor). */
export function ComposicaoDaIntegralidade({ k }: { k: KpiDaLideranca }) {
  const abertura = usarAberturaDeCard();
  const [corte, definirCorte] = useState("");
  const [cadastro, definirCadastro] = useState("");
  const [so, definirSo] = useState(false);
  const [dono, definirDono] = useState("");
  const [erro, definirErro] = useState<string | null>(null);
  const unicos = (f: (i: ItemDoKpi) => string | null | undefined) => [...new Set(k.itens.map(f).filter((v): v is string => !!v))];
  const itens = k.itens
    .filter((i) => !corte || i.corte === corte)
    .filter((i) => !cadastro || i.cadastro === cadastro)
    .filter((i) => !dono || i.responsavel === dono)
    .map((i) => ({ ...i, faltam: (i.faltam ?? []).filter((f) => !so || f.obrigatorio) }))
    .filter((i) => i.faltam.length > 0);
  const campos = itens.reduce((t, i) => t + i.faltam.length, 0);
  const secoes = [...new Set(itens.map((i) => i.secao ?? ""))];
  const selecao = (rotulo: string, valor: string, mudar: (v: string) => void, opcoes: string[], todos: string) => (
    <select className="selecao" aria-label={rotulo} value={valor} onChange={(e) => mudar(e.target.value)}>
      <option value="">{todos}</option>
      {opcoes.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>
  );
  return (
    <>
      <div className="integralidade-filtros">
        {selecao("Corte", corte, definirCorte, ["Novos", "Passado"], "Novos e Passado")}
        {selecao("Cadastro", cadastro, definirCadastro, unicos((i) => i.cadastro), "Todos os cadastros")}
        <select className="selecao" aria-label="Nível" value={so ? "obrigatorio" : ""} onChange={(e) => definirSo(e.target.value === "obrigatorio")}>
          <option value="">Obrigatórios e prioritários</option>
          <option value="obrigatorio">Só obrigatórios</option>
        </select>
        {selecao("Responsável", dono, definirDono, unicos((i) => i.responsavel), "Todos os responsáveis")}
        <button type="button" className="botao botao-secundario" onClick={() => {
          definirErro(null);
          api.baixarPendenciasDeCadastro((corte || undefined) as "Novos" | "Passado" | undefined)
            .catch(() => definirErro("Não foi possível baixar a planilha agora."));
        }}>Baixar planilha</button>
      </div>
      {erro && <p className="estado-texto estado-erro" role="alert">✗ {erro}</p>}
      <p className="composicao-linha-resumo" role="status">{itens.length} registro(s) · {campos} campo(s) em falta</p>
      {itens.length === 0 && <p className="numero-estado">Nada em falta com estes filtros.</p>}
      {secoes.map((secao) => {
        const deste = itens.filter((i) => (i.secao ?? "") === secao);
        return (
          <div key={secao}>
            <h3 className="numero-rotulo">{secao} · {deste.reduce((t, i) => t + i.faltam.length, 0)} pendência(s)</h3>
            <TabelaDeComposicao rotulo={secao} linhas={deste} chave={(i) => `${i.corte}-${i.grupo}`}
              colunas={[
                { titulo: "Registro", valor: (i) => i.grupo },
                { titulo: "Falta", valor: (i) => i.faltam.length,
                  mostrar: (i) => i.faltam.map((f) => {
                    const alvo = { cadastro: i.cadastro as CadastroDaLacuna, registro_id: i.registro_id ?? null, chave: f.chave ?? "",
                      grupo_id: i.grupo_id ?? null, empresa_id: i.empresa_id ?? null, contrato_id: i.contrato_id ?? null };
                    const nivel = f.obrigatorio ? "Obrigatório (vale 2)" : "Prioritário (vale 1)";
                    const texto = f.obrigatorio ? `! ${f.campo}` : f.campo;
                    const classe = `integralidade-campo ${f.obrigatorio ? "integralidade-obrigatorio" : ""}`;
                    // "ir à lacuna" (18/10/2026): o clique abre o card do registro já no campo.
                    return abertura && f.chave && lacunaTemCard(alvo) ? (
                      <button key={f.campo} type="button" className={`${classe} integralidade-ir`}
                        title={`${nivel}: abrir o card neste campo`} onClick={() => abertura.abrirLacuna(alvo)}>
                        {texto} <span aria-hidden="true">›</span>
                      </button>
                    ) : (
                      <span key={f.campo} className={classe} title={nivel}>{texto}</span>
                    );
                  }) },
              ]} />
          </div>
        );
      })}
    </>
  );
}

function Cartao({ k }: { k: KpiDaLideranca }) {
  return (
    <Indicador
      rotulo={k.titulo}
      tom={TOM[k.chave] ?? "marinho"}
      destaque={valorDoKpi(k)}
      valores={visoesDoChurn(k)}
      pendente={k.valor === null && k.chave !== "integralidade"}
      apoio={<>{k.resumo}{k.meta && <><br />Meta: {k.meta}</>}</>}
      etiqueta={
        <>
          <Detalhe k={k} />
          {k.falta.map((f) => (
            <p key={f} className="aviso-de-movimento" role="note" style={{ margin: "var(--e1) 0 0" }}>Falta: {f}</p>
          ))}
        </>
      }
      composicao={k.itens.length > 0 ? (k.chave === "integralidade" ? {
        titulo: k.titulo, subtitulo: "Todos os registros com pendência, para consertar aos poucos", quantos: k.itens.length,
        conteudo: () => <ComposicaoDaIntegralidade k={k} />,
      } : {
        titulo: k.titulo, subtitulo: NO_ANO.has(k.chave) ? "O que compõe o indicador no ano, até o fim do mês" : "O que compõe o indicador no mês", quantos: k.itens.length,
        conteudo: () => <ComposicaoDoKpi k={k} />,
      }) : undefined}
    >
      <p>{k.explicacao}</p>
      {k.meta && <p>Meta: {k.meta}</p>}
    </Indicador>
  );
}

export function KpisDaLideranca() {
  const meses = ultimosMeses();
  const [mes, definirMes] = useState(meses[0].valor);
  // Fechar um card aberto da composição recarrega os KPIs: o campo preenchido sai da lista da Integralidade.
  const versaoDosCards = usarAberturaDeCard()?.versao ?? 0;
  const { dados, carregando, erro, recarregar } = usarDados<Kpis>(() => api.kpisDaLideranca(mes), [mes, versaoDosCards]);
  return (
    <section aria-labelledby="kpis-titulo" style={{ display: "grid", gap: "var(--e3)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: "var(--e2)", flexWrap: "wrap" }}>
        <h2 className="plano-titulo" id="kpis-titulo" style={{ flex: 1, margin: 0 }}>KPIs da liderança</h2>
        <select className="selecao" aria-label="Mês dos KPIs" value={mes} onChange={(e) => definirMes(e.target.value)}>
          <optgroup label="Previsão">
            {proximosMeses().map((m) => <option key={m.valor} value={m.valor}>{m.rotulo}</option>)}
          </optgroup>
          <optgroup label="Até o mês atual">
            {meses.map((m) => <option key={m.valor} value={m.valor}>{m.rotulo}</option>)}
          </optgroup>
        </select>
      </div>
      <p className="campo-ajuda" style={{ margin: 0 }}>
        Só o Administrador vê. Valores em MRR: a parcela × 13 ÷ 12 (a consultoria vendida vai pelo valor total do serviço). "Falta" diz o que registrar para o KPI valer.
      </p>
      {carregando && !dados && <Carregando rotulo="Calculando os KPIs" />}
      {erro && <Erro mensagem={erro} aoTentarDeNovo={recarregar} />}
      {dados?.previsao && (
        <p className="campo-ajuda" role="note" style={{ margin: 0 }}>
          Previsão: o mês ainda não começou. Entram os contratos e serviços já cadastrados com data nele. Upsell, churn,
          cobertura e integralidade medem o que já aconteceu e só aparecem até o mês atual.
        </p>
      )}
      {dados && (
        <div className="numeros numeros-kpis">
          {dados.kpis.map((k) => <Cartao key={k.chave} k={k} />)}
        </div>
      )}
    </section>
  );
}
