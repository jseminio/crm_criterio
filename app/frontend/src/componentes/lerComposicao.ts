/** Lê o que o painel "Ver composição" está mostrando, para exportar em Excel ou PDF (pedido de Karine, 08/12/2026).
 *
 * As composições são componentes diferentes (KPIs, funil, MRR, carteira...). Em vez de cada uma montar o seu
 * arquivo, a leitura é da própria tela: as tabelas célula por célula (cabeçalho, linhas e o total) e as frases
 * fora delas, na ordem em que aparecem. O que a pessoa vê — inclusive a ordenação escolhida — é o que sai.
 *
 * Fica de fora: botões, campos, as explicações que só aparecem ao passar o mouse e as setas de ordenação.
 */

import type { ComposicaoExportada, TabelaExportada } from "../api/tipos";

const IGNORAR = "button, input, select, textarea, svg, script, style, [aria-hidden='true'], [role='tooltip'], .visualmente-oculto";
const BLOCOS_DE_TEXTO = new Set(["P", "LI", "H1", "H2", "H3", "H4", "H5", "H6", "DT", "DD", "FIGCAPTION", "LABEL"]);
const INLINE = new Set(["SPAN", "STRONG", "B", "EM", "I", "A", "SMALL", "BR", "ABBR", "TIME", "CODE", "SUP", "SUB", "MARK"]);
const SETAS = /^[\s▸▾▶▼▲⇅›»]+|[\s▸▾▶▼▲⇅]+$/g;

/** O texto do elemento sem o que é ignorado, com os espaços normalizados. O texto dos botões só entra quando o
 * botão é o próprio conteúdo da célula (cabeçalho ordenável, nome do cliente que abre a ficha). */
export function textoDe(el: Element, comBotoes = false): string {
  const partes: string[] = [];
  const andar = (n: Node) => {
    if (n.nodeType === Node.TEXT_NODE) {
      partes.push(n.textContent ?? "");
      return;
    }
    if (n.nodeType !== Node.ELEMENT_NODE) return;
    const e = n as Element;
    if (e.matches(IGNORAR) && !(comBotoes && e.tagName === "BUTTON")) return;
    if (e.tagName === "BR") partes.push(" ");
    e.childNodes.forEach(andar);
    if (!INLINE.has(e.tagName)) partes.push(" ");
  };
  el.childNodes.forEach(andar);
  return partes.join("").replace(/\s+/g, " ").replace(SETAS, "").trim();
}

function linhaDaTabela(tr: Element): string[] {
  return Array.from(tr.children)
    .filter((c) => c.tagName === "TD" || c.tagName === "TH")
    .flatMap((c) => {
      const texto = textoDe(c, true);
      const juntas = Number((c as HTMLTableCellElement).colSpan) || 1;
      return [texto, ...Array<string>(Math.max(0, juntas - 1)).fill("")];
    });
}

export function lerTabela(tabela: HTMLTableElement, titulo?: string | null): TabelaExportada {
  const filhasDe = (secao: Element | null | undefined) =>
    secao ? Array.from(secao.children).filter((x) => x.tagName === "TR") : [];
  let cabecalho: string[] = [];
  const cabecas = filhasDe(tabela.tHead);
  if (cabecas.length) cabecalho = linhaDaTabela(cabecas[cabecas.length - 1]);
  const corpo = Array.from(tabela.tBodies).flatMap((b) => filhasDe(b));
  if (!cabecas.length && corpo.length && Array.from(corpo[0].children).every((c) => c.tagName === "TH")) {
    cabecalho = linhaDaTabela(corpo.shift()!);
  }
  const linhas: string[][] = [];
  const rodape: string[][] = [];
  const grupos: (number | null)[] = [];
  for (const tr of corpo) {
    const valores = linhaDaTabela(tr);
    if (valores.every((v) => v === "")) continue;
    if (tr.classList.contains("composicao-total")) {
      rodape.push(valores);
      continue;
    }
    linhas.push(valores);
    grupos.push(grupoDaLinha(tr));
  }
  for (const tr of filhasDe(tabela.tFoot)) rodape.push(linhaDaTabela(tr));
  const tabelaLida: TabelaExportada = { titulo: titulo || tabela.getAttribute("aria-label") || null, cabecalho, linhas, rodape };
  // A tabela que já traz o CNPJ da linha (a lista de churn, 18/12/2026) não ganha outro Cliente e CNPJ na exportação.
  const jaTemCnpj = cabecalho.some((c) => c.trim().toUpperCase() === "CNPJ");
  if (!jaTemCnpj && grupos.some((g) => g !== null)) tabelaLida.grupos = grupos;
  return tabelaLida;
}

/** O cliente da linha (09/12/2026): o primeiro `data-grupo-id` dentro dela, posto pelo `LinkDoGrupo`. */
function grupoDaLinha(tr: Element): number | null {
  const marcado = tr.querySelector("[data-grupo-id]")?.getAttribute("data-grupo-id");
  const id = marcado ? Number(marcado) : NaN;
  return Number.isInteger(id) ? id : null;
}

/** As tabelas e as frases do painel, na ordem da tela. Um título (h2–h4) logo antes da tabela vira o título dela. */
export function lerComposicao(raiz: Element): Pick<ComposicaoExportada, "textos" | "tabelas"> {
  const textos: string[] = [];
  const tabelas: TabelaExportada[] = [];
  let tituloPendente: string | null = null;

  const soltarTitulo = () => {
    if (tituloPendente) textos.push(tituloPendente);
    tituloPendente = null;
  };
  const so_inline = (e: Element) => Array.from(e.children).every((c) => INLINE.has(c.tagName) || c.matches(IGNORAR));

  const andar = (e: Element) => {
    if (e.matches(IGNORAR)) return;
    if (e.tagName === "TABLE") {
      tabelas.push(lerTabela(e as HTMLTableElement, tituloPendente));
      tituloPendente = null;
      return;
    }
    if (/^H[1-6]$/.test(e.tagName)) {
      soltarTitulo();
      tituloPendente = textoDe(e) || null;
      return;
    }
    if (BLOCOS_DE_TEXTO.has(e.tagName) || so_inline(e)) {
      const texto = textoDe(e);
      if (texto) {
        soltarTitulo();
        textos.push(texto);
      }
      return;
    }
    Array.from(e.children).forEach(andar);
  };
  Array.from(raiz.children).forEach(andar);
  soltarTitulo();
  return { textos, tabelas };
}

/** As linhas do card do indicador: o nome, o número (ou as visões lado a lado) e o apoio. Sem o botão
 * "Ver composição" e sem a explicação que aparece ao passar o mouse. */
export function lerCard(card: Element): string[] {
  const linhas: string[] = [];
  const andar = (e: Element) => {
    if (e.matches(IGNORAR) || e.classList.contains("ind-janela")) return;
    if (e.classList.contains("ind-valores")) {
      for (const item of Array.from(e.children)) {
        const [rotulo, valor, ...apoio] = Array.from(item.children).map((x) => textoDe(x)).filter(Boolean);
        linhas.push([rotulo && valor ? `${rotulo}: ${valor}` : rotulo || valor, ...apoio].filter(Boolean).join(" · "));
      }
      return;
    }
    if (e.children.length === 0 || BLOCOS_DE_TEXTO.has(e.tagName) || Array.from(e.children).every((c) => INLINE.has(c.tagName))) {
      const texto = textoDe(e);
      if (texto) linhas.push(texto);
      return;
    }
    Array.from(e.children).forEach(andar);
  };
  Array.from(card.children).forEach(andar);
  return linhas;
}
