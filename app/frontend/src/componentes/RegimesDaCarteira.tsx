/** Quadro "Regimes tributários da carteira" na Saúde da carteira (pedido de Karine, amostra aprovada em 08/12/2026).
 *
 * Por regime: clientes, % dos clientes, CNPJs, MRR e % do MRR. Só a carteira ativa (a mesma conta do card "MRR
 * atual da carteira"); o MRR se divide pelo regime do CNPJ de cada contrato e o cliente com CNPJs em mais de um
 * regime conta no de maior MRR. "Ver composição" lista cliente a cliente (e exporta em Excel ou PDF).
 */

import { api } from "../api/cliente";
import type { ClienteDoRegime, RegimesDaCarteira as Regimes } from "../api/tipos";
import { dinheiro, percentual } from "../formato";
import { usarDados } from "../usarDados";
import { LinkDoGrupo } from "./AberturaDeCard";
import { Carregando, Erro } from "./estados";
import { BotaoDeComposicao, Explicavel } from "./Indicador";
import { TabelaDeComposicao } from "./TabelaDeComposicao";

const EXPLICACAO =
  "Só a carteira ativa: os clientes com contrato somado no MRR de hoje (a mesma conta do card MRR atual da carteira). " +
  "O MRR de cada contrato vai para o regime tributário do CNPJ do contrato. O cliente com CNPJs em mais de um regime " +
  "conta uma vez, no regime de maior MRR. O regime vem do cadastro da empresa.";

function ComposicaoDosRegimes({ itens }: { itens: ClienteDoRegime[] }) {
  return (
    <TabelaDeComposicao<ClienteDoRegime> rotulo="Clientes por regime" linhas={itens} chave={(i) => i.grupo_id}
      colunas={[
        { titulo: "Cliente", valor: (i) => i.grupo, mostrar: (i) => <LinkDoGrupo grupoId={i.grupo_id} nome={i.grupo} /> },
        { titulo: "Regime (maior MRR)", valor: (i) => i.regime },
        { titulo: "Outros regimes", valor: (i) => i.outros_regimes.join(", ") },
        { titulo: "CNPJs", valor: (i) => i.cnpjs, numerico: true },
        { titulo: "MRR", valor: (i) => Number(i.mrr), mostrar: (i) => dinheiro(i.mrr), numerico: true },
      ]} />
  );
}

export function QuadroDeRegimes({ r }: { r: Regimes }) {
  if (r.clientes === 0) {
    return <p className="numero-estado">Nenhum cliente com contrato no MRR hoje.</p>;
  }
  return (
    <>
      <table className="tabela regimes-tabela" aria-label="Regimes tributários da carteira">
        <thead>
          <tr>
            <th scope="col">Regime</th>
            <th scope="col" className="tabela-numero">Clientes</th>
            <th scope="col" className="tabela-numero">% dos clientes</th>
            <th scope="col" className="tabela-numero">CNPJs</th>
            <th scope="col" className="tabela-numero">MRR</th>
            <th scope="col" className="tabela-numero">% do MRR</th>
          </tr>
        </thead>
        <tbody>
          {r.linhas.map((l) => (
            <tr key={l.regime}>
              <td>{l.regime}</td>
              <td className="tabela-numero">{l.clientes || "—"}</td>
              <td className="tabela-numero">{l.clientes ? percentual(l.pct_clientes) : "—"}</td>
              <td className="tabela-numero">{l.cnpjs || "—"}</td>
              <td className="tabela-numero">{dinheiro(l.mrr)}</td>
              <td className="tabela-numero">
                <span className="regimes-pct">
                  {percentual(l.pct_mrr)}
                  <span className="regimes-barra" aria-hidden="true" style={{ width: `${Math.max(1, Math.min(60, Number(l.pct_mrr) * 0.6))}px` }} />
                </span>
              </td>
            </tr>
          ))}
          <tr className="composicao-total">
            <td>Total</td>
            <td className="tabela-numero">{r.clientes}</td>
            <td className="tabela-numero">100%</td>
            <td className="tabela-numero">{r.cnpjs}</td>
            <td className="tabela-numero">{dinheiro(r.mrr)}</td>
            <td className="tabela-numero">100%</td>
          </tr>
        </tbody>
      </table>
      {r.clientes_em_mais_de_um_regime > 0 && (
        <p className="regimes-nota">
          {r.clientes_em_mais_de_um_regime} cliente{r.clientes_em_mais_de_um_regime === 1 ? " tem" : "s têm"} contratos em
          mais de um regime: {r.clientes_em_mais_de_um_regime === 1 ? "conta" : "contam"} no regime de maior MRR. O MRR é
          dividido contrato a contrato.
        </p>
      )}
    </>
  );
}

export function RegimesDaCarteira() {
  const { dados, carregando, erro, recarregar } = usarDados<Regimes>(() => api.regimesDaCarteira(), []);
  return (
    <section className="regimes" aria-label="Regimes tributários da carteira">
      <div className="regimes-cabecalho">
        <h3 className="numero-rotulo">
          <Explicavel texto={EXPLICACAO}>Regimes tributários da carteira</Explicavel>
        </h3>
        {dados && dados.clientes > 0 && (
          <span className="regimes-resumo">
            {dados.clientes} clientes · {dados.cnpjs} CNPJs com contrato · MRR {dinheiro(dados.mrr)}
          </span>
        )}
      </div>
      {erro ? <Erro mensagem={erro} aoTentarDeNovo={recarregar} />
        : carregando || !dados ? <Carregando rotulo="Carregando os regimes" />
          : <QuadroDeRegimes r={dados} />}
      {dados && dados.clientes > 0 && (
        <BotaoDeComposicao rotulo="Ver composição" composicao={{
          titulo: "Regimes tributários da carteira",
          subtitulo: "Cada cliente da carteira ativa, no regime de maior MRR",
          quantos: dados.itens.length,
          conteudo: () => <ComposicaoDosRegimes itens={dados.itens} />,
        }} />
      )}
    </section>
  );
}
