/** "Exportar" no painel "Ver composição" (pedido de Karine, 08/12/2026): a leitura do que o painel mostra (as
 * tabelas, o total, as frases e o card) e os botões Excel e PDF, que mandam essa leitura para o servidor. */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/cliente";
import { LinkDoGrupo } from "./AberturaDeCard";
import { Indicador } from "./Indicador";
import { lerCard, lerComposicao } from "./lerComposicao";
import { TabelaDeComposicao } from "./TabelaDeComposicao";

vi.mock("../api/cliente", async () => {
  const real = await vi.importActual<typeof import("../api/cliente")>("../api/cliente");
  return { ...real, api: { exportarComposicao: vi.fn() } };
});

interface Linha { grupo: string; valor: number }
const LINHAS: Linha[] = [{ grupo: "Alfa Comércio", valor: 1300 }, { grupo: "Beta Serviços", valor: 4000 }];

function Conteudo() {
  return (
    <>
      <p className="composicao-linha-resumo"><strong>R$ 5.300,00</strong> · 2 serviço(s) no mês</p>
      <h3 className="numero-rotulo">Já era cliente (2)</h3>
      <TabelaDeComposicao<Linha> rotulo="Já era cliente" linhas={LINHAS} chave={(l) => l.grupo}
        colunas={[
          { titulo: "Cliente", valor: (l) => l.grupo, mostrar: (l) => <button type="button">{l.grupo}</button> },
          { titulo: "Valor", valor: (l) => l.valor, mostrar: (l) => `R$ ${l.valor.toLocaleString("pt-BR")},00`, numerico: true },
        ]}
        rodape={<tr className="composicao-total"><td>Total</td><td>R$ 5.300,00</td></tr>} />
      <p className="numero-estado">Nada ficou fora.</p>
    </>
  );
}

function abrir() {
  render(
    <Indicador rotulo="Consultoria vendida no mês" destaque="R$ 5.300,00" tom="rosa"
      apoio={<>2 serviço(s) pontual(is) <span>aceito(s) no mês</span></>}
      composicao={{ titulo: "Consultoria vendida no mês", subtitulo: "O que compõe o indicador no mês", quantos: 2,
        conteudo: () => <Conteudo /> }}>
      <p>Como se calcula</p>
    </Indicador>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Ver composição (2)" }));
  return screen.getByRole("dialog");
}

describe("Exportar a composição", () => {
  beforeEach(() => {
    vi.mocked(api.exportarComposicao).mockReset().mockResolvedValue(undefined);
  });

  it("lê a tabela com o título da seção, sem as setas de ordenar, e separa o total no rodapé", () => {
    const painel = abrir();
    const lido = lerComposicao(painel.querySelector(".composicao")!);
    expect(lido.textos).toEqual(["R$ 5.300,00 · 2 serviço(s) no mês", "Nada ficou fora."]);
    expect(lido.tabelas).toEqual([{
      titulo: "Já era cliente (2)",
      cabecalho: ["Cliente", "Valor"],
      linhas: [["Alfa Comércio", "R$ 1.300,00"], ["Beta Serviços", "R$ 4.000,00"]],
      rodape: [["Total", "R$ 5.300,00"]],
    }]);
  });

  it("manda o cliente (grupo) de cada linha marcada pelo LinkDoGrupo, para o servidor pôr Cliente e CNPJ", () => {
    const { container } = render(
      <div className="composicao">
        <TabelaDeComposicao<{ id: number | null; nome: string }> linhas={[{ id: 7, nome: "Grupo Alfa" }, { id: null, nome: "Lead" }]}
          chave={(l) => l.nome}
          colunas={[{ titulo: "Cliente", valor: (l) => l.nome, mostrar: (l) => <LinkDoGrupo grupoId={l.id} nome={l.nome} /> }]} />
      </div>,
    );
    const [tabela] = lerComposicao(container.querySelector(".composicao")!).tabelas;
    expect(tabela.linhas).toEqual([["Grupo Alfa"], ["Lead"]]);
    expect(tabela.grupos).toEqual([7, null]);
  });

  it("tabela que já traz o CNPJ não manda grupos, para não ganhar outro Cliente e CNPJ (18/12/2026)", () => {
    const { container } = render(
      <div className="composicao">
        <TabelaDeComposicao<{ id: number; nome: string; cnpj: string }> linhas={[{ id: 7, nome: "Grupo Alfa", cnpj: "12.345.678/0001-90" }]}
          chave={(l) => l.nome}
          colunas={[
            { titulo: "CNPJ", valor: (l) => l.cnpj },
            { titulo: "Grupo", valor: (l) => l.nome, mostrar: (l) => <LinkDoGrupo grupoId={l.id} nome={l.nome} /> },
          ]} />
      </div>,
    );
    const [tabela] = lerComposicao(container.querySelector(".composicao")!).tabelas;
    expect(tabela.cabecalho).toEqual(["CNPJ", "Grupo"]);
    expect(tabela.grupos).toBeUndefined();
  });

  it("tabela sem cliente não manda grupos", () => {
    const painel = abrir();
    expect(lerComposicao(painel.querySelector(".composicao")!).tabelas[0].grupos).toBeUndefined();
  });

  it("lê o card sem o botão e sem a explicação do mouse", () => {
    abrir();
    const card = screen.getByRole("heading", { name: "Consultoria vendida no mês", level: 3 }).closest("section")!;
    expect(lerCard(card)).toEqual(["Consultoria vendida no mês", "R$ 5.300,00", "2 serviço(s) pontual(is) aceito(s) no mês"]);
  });

  it("Excel e PDF mandam o card, as frases e as tabelas; erro aparece no painel", async () => {
    const painel = abrir();
    const grupo = within(painel).getByRole("group", { name: "Exportar a composição" });
    fireEvent.click(within(grupo).getByRole("button", { name: "Excel" }));
    await waitFor(() => expect(api.exportarComposicao).toHaveBeenCalledTimes(1));
    const [dados, formato] = vi.mocked(api.exportarComposicao).mock.calls[0];
    expect(formato).toBe("xlsx");
    expect(dados).toMatchObject({
      titulo: "Consultoria vendida no mês", subtitulo: "O que compõe o indicador no mês",
      card: ["Consultoria vendida no mês", "R$ 5.300,00", "2 serviço(s) pontual(is) aceito(s) no mês"],
      tabelas: [{ titulo: "Já era cliente (2)", cabecalho: ["Cliente", "Valor"] }],
    });

    vi.mocked(api.exportarComposicao).mockRejectedValueOnce(new Error("O seu perfil não libera esta ação."));
    await waitFor(() => expect(within(grupo).getByRole("button", { name: "PDF" })).toBeEnabled());
    fireEvent.click(within(grupo).getByRole("button", { name: "PDF" }));
    expect(await within(painel).findByRole("alert")).toHaveTextContent("O seu perfil não libera esta ação.");
    expect(vi.mocked(api.exportarComposicao).mock.calls[1][1]).toBe("pdf");
  });
});
