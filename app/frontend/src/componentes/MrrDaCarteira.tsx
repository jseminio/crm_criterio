/** MRR atual da carteira inteira, contratado × recebido (pedido de Eduardo em 10/10/2026).
 *
 * É o KPI oficial de MRR: a carteira inteira, em bruto, parcela × 13 ÷ 12. **Não muda com os filtros
 * do funil.** O recebido vem da planilha importada em Gestão de contratos (só o Administrador) e se
 * compara com o esperado do mês: a parcela, sem o 13 ÷ 12 (em dezembro, a 13ª).
 *
 * A composição também mostra a previsão dos próximos 12 meses (pedido de Karine em 28/12/2026): o esperado de cada
 * mês futuro pelos contratos de hoje.
 */

import { useState } from "react";
import { api } from "../api/cliente";
import type { GrupoDaCarteira, MrrDaCarteira as Carteira, SituacaoDoRecebido } from "../api/tipos";
import { data, dataHora, dinheiro, dinheiroCurto } from "../formato";
import { usarDados } from "../usarDados";
import { Carregando, Erro } from "./estados";
import { TabelaDeComposicao } from "./TabelaDeComposicao";
import { Indicador } from "./Indicador";
import { LinkDoGrupo } from "./AberturaDeCard";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const MESES_LONGOS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
  "novembro", "dezembro"];

export function mesCurto(competencia: string): string {
  const [ano, mes] = competencia.split("-");
  return `${MESES[Number(mes) - 1]}/${ano}`;
}

function mesLongo(competencia: string): string {
  const [ano, mes] = competencia.split("-");
  return `${MESES_LONGOS[Number(mes) - 1]} de ${ano}`;
}

/** A competência a `distancia` meses de hoje, como "AAAA-MM". */
function competenciaA(distancia: number, hoje: Date): string {
  const d = new Date(hoje.getFullYear(), hoje.getMonth() + distancia, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** Os últimos 12 meses, do atual para trás. */
function ultimosMeses(hoje = new Date()): string[] {
  return Array.from({ length: 12 }, (_, i) => competenciaA(-i, hoje));
}

/** Os próximos 12 meses, a partir do seguinte ao atual: a previsão. */
function proximosMeses(hoje = new Date()): string[] {
  return Array.from({ length: 12 }, (_, i) => competenciaA(i + 1, hoje));
}

const TOM_DA_SITUACAO: Record<SituacaoDoRecebido, string> = {
  "Em dia": "ganho", Parcial: "espera", "Em aberto": "perda", "Sem registro": "neutra",
};

function pct(parte: string | number, todo: string | number): string {
  const t = Number(todo);
  return t > 0 ? `${((Number(parte) / t) * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%` : "—";
}

/** O card do funil. */
export function MrrDaCarteira() {
  const { dados, carregando, erro, recarregar } = usarDados<Carteira>(() => api.mrrDaCarteira(), []);
  if (carregando && !dados) return <Carregando rotulo="Somando a carteira" />;
  if (erro) return <Erro mensagem={erro} aoTentarDeNovo={recarregar} />;
  if (!dados) return null;
  const mes = mesCurto(dados.competencia);
  return (
    <Indicador
      rotulo="MRR atual da carteira"
      tom="marinho"
      className="ind-mrr"
      destaque={dinheiro(dados.mrr)}
      apoio={
        <>
          {dados.contratos} contratos · {dados.grupos} grupos · {pct(dados.mrr, dados.meta)} da meta
          <br />
          Recebido em {mes}:{" "}
          {dados.mes_importado ? `${dinheiroCurto(dados.recebido)} de ${dinheiroCurto(dados.esperado)}` : "sem registro"}
          {dados.em_aviso_contratos > 0 && (
            <>
              <br />
              {dinheiroCurto(dados.em_aviso)} em aviso de saída ({dados.em_aviso_contratos} contrato{dados.em_aviso_contratos === 1 ? "" : "s"})
            </>
          )}
        </>
      }
      composicao={{
        titulo: "MRR atual da carteira",
        subtitulo: "Contratado e recebido por cliente",
        quantos: dados.itens.length,
        conteudo: () => <ComposicaoDaCarteira inicial={dados} />,
      }}
    >
      <ExplicacaoDoMrr dados={dados} />
    </Indicador>
  );
}

export function ExplicacaoDoMrr({ dados }: { dados: Carteira }) {
  return (
    <>
      <p><strong>Contratado:</strong> {dinheiro(dados.mrr)} por mês. Soma da parcela mensal dos {dados.contratos} contratos
        ativos, em bruto, × 13 ÷ 12 (13 parcelas no ano). Carteira inteira: não muda com os filtros do funil.</p>
      <p><strong>Recebido:</strong> o que entrou no caixa na competência, pela planilha importada em Gestão de contratos.
        Compara com o esperado do mês: a parcela, sem o 13 ÷ 12 (em dezembro conta a 13ª).</p>
      <p>Meta {dinheiro(dados.meta)} · alerta {dinheiro(dados.alerta)} (Configurações › Metas).</p>
      {Number(dados.suspenso) > 0 && <p>{dinheiro(dados.suspenso)} em contratos suspensos ficam à parte.</p>}
      {dados.sem_preco_mensal > 0 && <p>{dados.sem_preco_mensal} contrato(s) sem preço mensal ficaram fora da soma.</p>}
      {dados.em_aviso_contratos > 0 && (
        <p>{dinheiro(dados.em_aviso)} em aviso de saída: o cliente anunciou a saída; segue no MRR até a saída efetiva.</p>
      )}
    </>
  );
}

/** A lista do painel: um cliente por linha, do maior MRR para o menor; clicar abre os contratos. */
export function ComposicaoDaCarteira({ inicial }: { inicial?: Carteira }) {
  const meses = ultimosMeses();
  const futuros = proximosMeses();
  const [competencia, definirCompetencia] = useState(inicial?.competencia ?? meses[0]);
  const [abertos, definirAbertos] = useState<Set<number>>(new Set());
  const { dados, carregando, erro, recarregar } = usarDados<Carteira>(
    () => (inicial && competencia === inicial.competencia ? Promise.resolve(inicial) : api.mrrDaCarteira(competencia)),
    [competencia],
  );

  // Mês que ainda não começou: só o esperado. Se já houver recebimento importado nele, vale a comparação de sempre.
  const previsao = !!dados && dados.competencia > meses[0] && !dados.mes_importado;

  const alternar = (id: number) =>
    definirAbertos((atual) => {
      const novo = new Set(atual);
      if (novo.has(id)) novo.delete(id);
      else novo.add(id);
      return novo;
    });

  return (
    <>
      <label className="campo">
        <span className="campo-rotulo">Competência do recebido</span>
        <select className="selecao" value={competencia} onChange={(e) => definirCompetencia(e.target.value)}>
          <optgroup label="Previsão">
            {futuros.map((m) => <option key={m} value={m}>{mesCurto(m)}</option>)}
          </optgroup>
          <optgroup label="Até o mês atual">
            {meses.map((m) => <option key={m} value={m}>{mesCurto(m)}</option>)}
          </optgroup>
        </select>
      </label>
      {carregando && !dados && <Carregando rotulo="Somando a carteira" />}
      {erro && <Erro mensagem={erro} aoTentarDeNovo={recarregar} />}
      {dados && (
        <>
          <div className="composicao-resumo">
            <div><span className="numero-rotulo">Contratado (MRR)</span><strong>{dinheiro(dados.mrr)}</strong>
              <span className="numero-nota">{dados.contratos} contratos · {dados.grupos} grupos</span></div>
            <div><span className="numero-rotulo">Esperado em {mesLongo(dados.competencia)}</span><strong>{dinheiro(dados.esperado)}</strong>
              <span className="numero-nota">parcela, sem o 13 ÷ 12</span></div>
            <div><span className="numero-rotulo">Recebido em {mesLongo(dados.competencia)}</span>
              <strong>{dados.mes_importado ? dinheiro(dados.recebido) : previsao ? "Mês ainda não começou" : "Sem registro"}</strong>
              <span className="numero-nota">
                {dados.mes_importado
                  ? `${pct(dados.recebido, dados.esperado)} do esperado · ${dados.grupos_registrados} clientes na planilha`
                  : previsao ? "só a previsão do esperado" : "a planilha do mês ainda não foi importada"}
              </span></div>
          </div>
          {previsao && (
            <p className="numero-nota">
              Previsão pelos contratos cadastrados hoje: reajuste futuro, cliente novo e saída ainda não registrada não entram.
            </p>
          )}
          {dados.mes_importado && dados.importado_em && (
            <p className="numero-nota">Planilha importada em {dataHora(dados.importado_em)}{dados.importado_por ? ` por ${dados.importado_por}` : ""}.</p>
          )}
          {Number(dados.recebido_fora) > 0 && (
            <p className="numero-nota">
              {dinheiro(dados.recebido_fora)} recebidos de clientes sem parcela esperada no mês (pontual ou contrato encerrado)
              ficam fora da comparação.
            </p>
          )}
          <TabelaDeComposicao rotulo="Composição do MRR da carteira" linhas={dados.itens} chave={(g) => g.grupo_id}
            colunas={[
              { titulo: "Cliente", valor: (g) => g.grupo },
              { titulo: "Contratos", valor: (g) => g.contratos, numerico: true },
              { titulo: "MRR contratado", valor: (g) => Number(g.mrr), numerico: true },
              { titulo: "Esperado", valor: (g) => Number(g.esperado) || null, numerico: true },
              { titulo: "Recebido", valor: (g) => (dados.mes_importado || Number(g.recebido) > 0 ? Number(g.recebido) : null), numerico: true },
              { titulo: "Situação", valor: (g) => (previsao && g.situacao ? "Previsto" : g.situacao) },
            ]}
            linha={(g) => <LinhaDoGrupo g={g} aberto={abertos.has(g.grupo_id)} aoAlternar={alternar} importado={dados.mes_importado}
              previsao={previsao} />}
            rodape={
              <tr className="composicao-total">
                <td>Total</td>
                <td className="tabela-numero">{dados.contratos}</td>
                <td className="tabela-numero">{dinheiro(dados.mrr)}</td>
                <td className="tabela-numero">{dinheiro(dados.esperado)}</td>
                <td className="tabela-numero">{dados.mes_importado ? dinheiro(dados.recebido) : "—"}</td>
                <td />
              </tr>
            } />
        </>
      )}
    </>
  );
}

const PARTE: Record<string, string> = {
  somado: "no MRR", suspenso: "suspenso, à parte", sem_preco: "sem preço mensal, fora da soma",
  a_comecar: "entra no MRR no 1º recebimento",
  encerrado: "encerrado depois do mês",
};

function LinhaDoGrupo({ g, aberto, aoAlternar, importado, previsao }: {
  g: GrupoDaCarteira; aberto: boolean; aoAlternar: (id: number) => void; importado: boolean; previsao: boolean;
}) {
  return (
    <>
      <tr>
        <td>
          <button type="button" className="link-de-tabela" aria-expanded={aberto} onClick={() => aoAlternar(g.grupo_id)}
            aria-label={`${aberto ? "Recolher" : "Abrir"} os contratos de ${g.grupo}`}>
            {aberto ? "▾" : "▸"}
          </button>{" "}
          <LinkDoGrupo grupoId={g.grupo_id} nome={g.grupo} />
        </td>
        <td className="tabela-numero">{g.contratos}</td>
        <td className="tabela-numero">{dinheiro(g.mrr)}</td>
        <td className="tabela-numero">{Number(g.esperado) > 0 ? dinheiro(g.esperado) : "—"}</td>
        <td className="tabela-numero">{importado || Number(g.recebido) > 0 ? dinheiro(g.recebido) : "—"}</td>
        <td>
          {g.situacao
            ? <span className={`etiqueta etiqueta-${TOM_DA_SITUACAO[g.situacao]}`}>{previsao ? "Previsto" : g.situacao}</span>
            : <span className="numero-nota">sem parcela no mês</span>}
        </td>
      </tr>
      {aberto && g.itens.map((c) => (
        <tr key={c.id} className="composicao-sub">
          <td>
            {c.escopo ?? "Contrato"} {c.empresa ? `· ${c.empresa}` : ""} <span className="numero-nota">({PARTE[c.parte]})</span>
            {c.saida_em && <span className="etiqueta etiqueta-espera" style={{ marginLeft: "var(--e1)" }}>sai em {data(c.saida_em)}</span>}
          </td>
          <td />
          <td className="tabela-numero">{c.mrr !== null ? dinheiro(c.mrr) : "—"}</td>
          <td className="tabela-numero">{Number(c.esperado) > 0 ? dinheiro(c.esperado) : "—"}</td>
          <td />
          <td />
        </tr>
      ))}
    </>
  );
}
