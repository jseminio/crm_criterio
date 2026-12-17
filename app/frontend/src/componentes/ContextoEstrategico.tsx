/** Contexto para o planejamento estratégico (amostra aprovada por Eduardo em 17/12/2026): baixa um Markdown com tudo
 * o que o CRM registra, para levar a outra IA. Só o Administrador (a tela decide quem vê; a rota confere de novo). */

import { useState } from "react";
import { baixarArquivo, ErroDaApi } from "../api/cliente";

const MESES = [
  "janeiro", "fevereiro", "março", "abril", "maio", "junho",
  "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
];

export function ContextoEstrategico({ hoje = new Date() }: { hoje?: Date }) {
  const anoAtual = hoje.getFullYear();
  const [ano, definirAno] = useState(anoAtual);
  const [mes, definirMes] = useState(hoje.getMonth() + 1);
  const [comNomes, definirComNomes] = useState(false);
  const [gerando, definirGerando] = useState(false);
  const [falha, definirFalha] = useState<string | null>(null);
  const ultimoMes = ano === anoAtual ? hoje.getMonth() + 1 : 12;

  function trocarAno(novo: number) {
    definirAno(novo);
    definirMes(novo === anoAtual ? Math.min(mes, hoje.getMonth() + 1) : 12);
  }

  async function baixar() {
    definirFalha(null);
    definirGerando(true);
    const ate = `${ano}-${String(mes).padStart(2, "0")}`;
    const busca = new URLSearchParams({ ate, ano: String(ano), com_nomes: String(comNomes) });
    try {
      await baixarArquivo(`/api/inteligencia/contexto-estrategico?${busca}`, `contexto-crm-${ano}-ate-${ate}.md`);
    } catch (e) {
      definirFalha(e instanceof ErroDaApi ? e.message : "Não consegui gerar o arquivo. Tente de novo.");
    } finally {
      definirGerando(false);
    }
  }

  return (
    <section className="numero contexto-estrategico" aria-labelledby="contexto-estrategico-titulo">
      <h3 id="contexto-estrategico-titulo" className="contexto-estrategico-titulo">
        Contexto para o planejamento estratégico
      </h3>
      <p className="campo-ajuda">
        Um arquivo Markdown com tudo o que o CRM registra, para levar a outra IA: metas, plano de MRR, KPIs da liderança
        mês a mês, funil comercial, quatro fases, leads e SDR de IA, carteira, funil de parceiros e o que falta
        registrar. Os números são os destas telas.
      </p>
      <div className="contexto-estrategico-campos">
        <div className="campo-bloco">
          <label className="campo-rotulo" htmlFor="contexto-ano">Ano</label>
          <select id="contexto-ano" className="entrada" value={ano} onChange={(e) => trocarAno(Number(e.target.value))}>
            {[anoAtual, anoAtual - 1, anoAtual - 2].map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>
        <div className="campo-bloco">
          <label className="campo-rotulo" htmlFor="contexto-mes">Até o mês</label>
          <select id="contexto-mes" className="entrada" value={mes} onChange={(e) => definirMes(Number(e.target.value))}>
            {MESES.slice(0, ultimoMes).map((nome, i) => <option key={nome} value={i + 1}>{nome}</option>)}
          </select>
        </div>
        <label className="contexto-estrategico-nomes">
          <input type="checkbox" checked={comNomes} onChange={(e) => definirComNomes(e.target.checked)} />
          Incluir os nomes de clientes e parceiros
        </label>
        <button type="button" className="botao contexto-estrategico-botao" disabled={gerando} onClick={() => void baixar()}>
          {gerando ? "Gerando…" : "⬇ Baixar Markdown"}
        </button>
      </div>
      <p className="campo-ajuda">
        Sem nomes, o arquivo leva só números e as iniciais da equipe. Com nomes, entram os 30 maiores clientes e os
        parceiros um a um: cuidado ao colar em outra IA. Só o Administrador vê este bloco.
      </p>
      {gerando && <p className="campo-ajuda" role="status">Juntando os números do ano. Leva alguns segundos.</p>}
      {falha && <p className="estado-texto estado-erro" role="alert">✗ {falha}</p>}
    </section>
  );
}
