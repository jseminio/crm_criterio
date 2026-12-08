/** Quadro "Regimes tributários da carteira" (amostra aprovada em 08/12/2026): linhas por regime com clientes, CNPJs,
 * MRR e percentuais, o total, a nota de quem tem mais de um regime e a composição por cliente. */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/cliente";
import type { RegimesDaCarteira as Regimes } from "../api/tipos";
import { ProvedorDeCards } from "./AberturaDeCard";
import { RegimesDaCarteira } from "./RegimesDaCarteira";

vi.mock("../api/cliente", async () => {
  const real = await vi.importActual<typeof import("../api/cliente")>("../api/cliente");
  return { ...real, api: { regimesDaCarteira: vi.fn(), grupo: vi.fn(), exportarComposicao: vi.fn() } };
});

const REGIMES: Regimes = {
  mrr: "13000.00", clientes: 2, cnpjs: 3, clientes_em_mais_de_um_regime: 1,
  linhas: [
    { regime: "Lucro Real", clientes: 1, pct_clientes: "50.0", cnpjs: 1, mrr: "10000.00", pct_mrr: "76.9" },
    { regime: "Simples Nacional", clientes: 1, pct_clientes: "50.0", cnpjs: 2, mrr: "2500.00", pct_mrr: "19.2" },
    { regime: "Contrato sem CNPJ", clientes: 0, pct_clientes: "0.0", cnpjs: 0, mrr: "500.00", pct_mrr: "3.8" },
  ],
  itens: [
    { grupo_id: 1, grupo: "Grupo Alfa", regime: "Lucro Real", outros_regimes: ["Contrato sem CNPJ"], cnpjs: 1, mrr: "10500.00" },
    { grupo_id: 2, grupo: "Beta", regime: "Simples Nacional", outros_regimes: [], cnpjs: 2, mrr: "2500.00" },
  ],
};

describe("Regimes tributários da carteira", () => {
  beforeEach(() => {
    vi.mocked(api.regimesDaCarteira).mockReset().mockResolvedValue(REGIMES);
  });

  it("mostra cada regime com clientes, CNPJs, MRR e percentuais, e o total", async () => {
    render(<ProvedorDeCards listas={null}><RegimesDaCarteira /></ProvedorDeCards>);
    const tabela = await screen.findByRole("table", { name: "Regimes tributários da carteira" });
    const linhas = within(tabela).getAllByRole("row").map((l) => Array.from(l.querySelectorAll("th, td")).map((c) => c.textContent));
    expect(linhas[1]).toEqual(["Lucro Real", "1", "50,0%", "1", expect.stringContaining("10.000,00"), "76,9%"]);
    expect(linhas[3]).toEqual(["Contrato sem CNPJ", "—", "—", "—", expect.stringContaining("500,00"), "3,8%"]);
    expect(linhas[4]).toEqual(["Total", "2", "100%", "3", expect.stringContaining("13.000,00"), "100%"]);
    expect(screen.getByText(/1 cliente tem contratos em mais de um regime/)).toBeInTheDocument();
    expect(screen.getByText(/2 clientes · 3 CNPJs com contrato/)).toBeInTheDocument();
  });

  it("a composição lista cliente a cliente com o regime principal e os outros", async () => {
    render(<ProvedorDeCards listas={null}><RegimesDaCarteira /></ProvedorDeCards>);
    fireEvent.click(await screen.findByRole("button", { name: "Ver composição: Regimes tributários da carteira" }));
    const painel = screen.getByRole("dialog");
    const linha = within(painel).getByRole("row", { name: /Grupo Alfa/ });
    expect(within(linha).getAllByRole("cell").map((c) => c.textContent)).toEqual(
      ["Grupo Alfa", "Lucro Real", "Contrato sem CNPJ", "1", expect.stringContaining("10.500,00")]);
    expect(within(painel).getByRole("button", { name: "Excel" })).toBeInTheDocument();
  });

  it("carteira vazia avisa em vez de mostrar tabela", async () => {
    vi.mocked(api.regimesDaCarteira).mockResolvedValue({ ...REGIMES, clientes: 0, cnpjs: 0, mrr: "0", linhas: [], itens: [] });
    render(<ProvedorDeCards listas={null}><RegimesDaCarteira /></ProvedorDeCards>);
    expect(await screen.findByText("Nenhum cliente com contrato no MRR hoje.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
