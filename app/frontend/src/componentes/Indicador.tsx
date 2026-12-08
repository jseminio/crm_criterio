/** O indicador do CRM (padrão pedido por Eduardo em 10/10/2026, para todos os indicadores):
 *
 * 1. **explicação ao passar o mouse** (ou ao focar com o teclado): como o número é calculado;
 * 2. **botão "Ver composição"**: abre o painel lateral com a lista de dados que compõem o número,
 *    cada um com o seu valor ao lado. A lista vem da mesma conta do número e soma o mesmo total.
 *
 * Estado nunca só pela cor (PAD-002): a etiqueta traz a palavra.
 */

import { useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { api } from "../api/cliente";
import { lerCard, lerComposicao } from "./lerComposicao";
import { Modal } from "./Modal";

export type Tom = "azul" | "verde" | "ambar" | "vermelho" | "dourado" | "violeta" | "rosa" | "marinho";

export interface Composicao {
  /** Título do painel lateral. */
  titulo: string;
  subtitulo?: string;
  /** Quantos itens a lista tem, para o rótulo do botão ("Ver composição (34)"). */
  quantos?: number;
  /** O conteúdo do painel; só é montado quando a pessoa abre (carrega sob demanda). */
  conteudo: () => ReactNode;
}

export function Indicador({
  rotulo,
  destaque,
  apoio,
  etiqueta,
  tom,
  children,
  pendente = false,
  composicao,
  valores,
  className = "",
}: {
  rotulo: string;
  destaque?: string;
  /** Duas (ou mais) visões do mesmo indicador lado a lado, no lugar do destaque único (13/10/2026: o churn por
   * grupos e por faturamento). */
  valores?: { rotulo: string; valor: string; apoio?: string }[];
  apoio?: ReactNode;
  etiqueta?: ReactNode;
  tom: Tom;
  /** A explicação: aparece ao passar o mouse ou ao focar o indicador. */
  children?: ReactNode;
  pendente?: boolean;
  composicao?: Composicao;
  className?: string;
}) {
  const id = useId();
  const [aberto, definirAberto] = useState(false);
  const card = useRef<HTMLElement>(null);
  return (
    <section
      ref={card}
      className={`numero ind ind-${tom} ${pendente ? "numero-pendente" : ""} ${className}`}
      tabIndex={0}
      aria-describedby={children ? id : undefined}
    >
      <h3 className="numero-rotulo ind-rotulo">{rotulo}</h3>
      {valores ? (
        <div className="ind-valores">
          {valores.map((v) => (
            <div className="ind-valores-item" key={v.rotulo}>
              <p className="ind-valores-rotulo">{v.rotulo}</p>
              <p className="numero-valor ind-valor">{v.valor}</p>
              {v.apoio && <p className="ind-valores-apoio">{v.apoio}</p>}
            </div>
          ))}
        </div>
      ) : destaque ? <p className="numero-valor ind-valor">{destaque}</p> : <p className="ind-valor ind-valor-pendente">Não calculável</p>}
      {apoio && <p className="ind-apoio">{apoio}</p>}
      {etiqueta}
      {composicao && (
        <button type="button" className="ind-composicao" onClick={() => definirAberto(true)}>
          Ver composição{composicao.quantos !== undefined ? ` (${composicao.quantos})` : ""}
        </button>
      )}
      {children && (
        <div className="numero-detalhe ind-janela" role="tooltip" id={id}>
          {children}
        </div>
      )}
      {aberto && composicao && (
        <PainelDaComposicao composicao={composicao} aoFechar={() => definirAberto(false)}
          linhasDoCard={() => (card.current ? lerCard(card.current) : [])} />
      )}
    </section>
  );
}

/** Botão "Ver composição" solto, para números que não estão num card (linha de tabela, rodapé). */
export function BotaoDeComposicao({ composicao, rotulo = "ver" }: { composicao: Composicao; rotulo?: string }) {
  const [aberto, definirAberto] = useState(false);
  return (
    <>
      <button type="button" className="ind-composicao ind-composicao-solto" onClick={() => definirAberto(true)}
        aria-label={`Ver composição: ${composicao.titulo}`}>
        {rotulo}{composicao.quantos !== undefined ? ` (${composicao.quantos})` : ""}
      </button>
      {aberto && <PainelDaComposicao composicao={composicao} aoFechar={() => definirAberto(false)} />}
    </>
  );
}

/** No `body`, fora do card: senão o foco dentro do modal manteria aberta a explicação do card. Em modal desde
 * 15/10/2026 (sugestão do Jesse): a composição é leitura de tabela e ganha largura.
 *
 * "Exportar" (08/12/2026, pedido de Karine): Excel ou PDF do que o painel está mostrando, com o card no topo. */
function PainelDaComposicao({ composicao, aoFechar, linhasDoCard }: {
  composicao: Composicao;
  aoFechar: () => void;
  linhasDoCard?: () => string[];
}) {
  const conteudo = useRef<HTMLDivElement>(null);
  const [gerando, definirGerando] = useState<"xlsx" | "pdf" | null>(null);
  const [erro, definirErro] = useState<string | null>(null);

  async function exportar(formato: "xlsx" | "pdf") {
    if (!conteudo.current || gerando) return;
    definirGerando(formato);
    definirErro(null);
    try {
      await api.exportarComposicao({
        titulo: composicao.titulo,
        subtitulo: composicao.subtitulo ?? null,
        card: linhasDoCard?.() ?? [],
        ...lerComposicao(conteudo.current),
      }, formato);
    } catch (falha) {
      definirErro(falha instanceof Error ? falha.message : "Não consegui gerar o arquivo. Tente de novo.");
    } finally {
      definirGerando(null);
    }
  }

  return createPortal(
    <Modal titulo={composicao.titulo} subtitulo={composicao.subtitulo} aoFechar={aoFechar}>
      <div className="composicao-exportar" role="group" aria-label="Exportar a composição">
        <span className="composicao-exportar-rotulo">Exportar</span>
        <button type="button" className="botao botao-secundario botao-pequeno" onClick={() => exportar("xlsx")} disabled={gerando !== null}>
          {gerando === "xlsx" ? "Gerando…" : "Excel"}
        </button>
        <button type="button" className="botao botao-secundario botao-pequeno" onClick={() => exportar("pdf")} disabled={gerando !== null}>
          {gerando === "pdf" ? "Gerando…" : "PDF"}
        </button>
        {erro && <span className="composicao-exportar-erro" role="alert">{erro}</span>}
      </div>
      <div className="composicao" ref={conteudo}>{composicao.conteudo()}</div>
    </Modal>,
    document.body,
  );
}

/** A explicação ao passar o mouse (ou com Tab) para um número que não está num card: título de bloco, linha
 * de tabela. Mesma janela do `Indicador`. */
export function Explicavel({ texto, children }: { texto: ReactNode; children: ReactNode }) {
  const id = useId();
  return (
    <span className="explicavel" tabIndex={0} aria-describedby={id}>
      {children}
      <span className="explicavel-janela" role="tooltip" id={id}>{texto}</span>
    </span>
  );
}
