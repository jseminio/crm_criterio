import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/cliente";
import type { Mrr } from "../api/tipos";
import { inicioDoPeriodo, Receita } from "./Receita";

vi.mock("../api/cliente", async () => {
  const real = await vi.importActual<typeof import("../api/cliente")>("../api/cliente");
  return { ...real, api: { mrr: vi.fn(), itensDoMovimento: vi.fn().mockResolvedValue({ de: "", ate: "", itens: [] }) } };
});

const AVISO = "Só entram os contratos registrados no CRM. A carteira anterior ainda não foi carregada.";

const mrr = (o: Partial<Mrr> = {}, mov: Partial<Mrr["movimento"]> = {}, atual: Partial<Mrr["atual"]> = {}): Mrr => ({
  atual: { valor: "0.00", contratos: 0, suspenso_valor: "0.00", suspenso_contratos: 0, sem_preco_mensal: 0, grupos: 0, ticket_por_grupo: null, mediana_por_grupo: null, ...atual },
  movimento: {
    de: "2026-09-01", ate: "2026-09-25", mrr_inicio: "0.00", novo: "0.00", expansao: "0.00", reajuste: "0.00",
    contracao: "0.00", churn_cliente: "0.00", churn_criterio: "0.00", churn: "0.00", mrr_fim: "0.00",
    variacao: "0.00", nrr: null, grr: null, ...mov,
  },
  contratos_registrados: 0, contratos_da_carteira_anterior: 0, cobertura_completa: false, aviso: AVISO, imposto: "0.11", contratos_liquidos: 0, contratos_sem_base: 0,
  meta: "400000", alerta: "200000", contra_a_meta: null, falta_para_a_meta: null, ...o,
});

describe("Receita (MRR)", () => {
  beforeEach(() => vi.clearAllMocks());

  it("sempre avisa que o MRR é parcial, mesmo com valor", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_registrados: 2 }, {}, { valor: "9000.00", contratos: 2 }));
    render(<Receita />);
    expect(await screen.findByText(/MRR parcial/)).toBeInTheDocument();
    expect(screen.getByText(/carteira anterior ainda não foi carregada/)).toBeInTheDocument();
    expect(screen.getByText(/2 contratos ativos/)).toBeInTheDocument();
  });

  it("mostra o ticket médio por grupo com a mediana ao lado", async () => {
    vi.mocked(api.mrr).mockResolvedValue(
      mrr({ contratos_registrados: 58 }, {}, { valor: "225141.20", contratos: 57, grupos: 30, ticket_por_grupo: "7504.71", mediana_por_grupo: "3481.42" }),
    );
    render(<Receita />);
    expect(await screen.findByText(/7\.504,71/)).toBeInTheDocument();
    expect(screen.getByText(/3\.481,42/)).toBeInTheDocument();
    expect(screen.getByText(/30 grupos/)).toBeInTheDocument();
    expect(screen.getByText(/não é venda nova/i)).toBeInTheDocument();
  });

  it("sem contrato ativo não mostra ticket, em vez de zero", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr());
    render(<Receita />);
    await screen.findByText(/MRR parcial/);
    expect(screen.queryByText(/ticket médio por grupo/i)).toBeNull();
  });

  it("com a carteira carregada o aviso deixa de dizer 'parcial' e pede para conferir a fonte", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ cobertura_completa: true, contratos_da_carteira_anterior: 58, aviso: "Inclui a carteira anterior ao CRM." }));
    render(<Receita />);
    expect(await screen.findByText("Confira a fonte.")).toBeInTheDocument();
    expect(screen.queryByText(/MRR parcial/)).toBeNull();
  });

  it("com a carteira inteira compara com a meta oficial, com ícone e texto", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr(
      { cobertura_completa: true, contratos_da_carteira_anterior: 58, aviso: "Inclui a carteira anterior ao CRM.",
        contra_a_meta: "entre", falta_para_a_meta: "173658.80" },
      {}, { valor: "226341.20", contratos: 58 },
    ));
    render(<Receita />);
    expect(await screen.findByText("MRR da carteira")).toBeInTheDocument();
    expect(screen.getByText("Entre o alerta e a meta")).toHaveClass("etiqueta-espera");
    expect(screen.getByText(/falta R\$ 173\.658,80 para a meta de R\$ 400\.000,00/)).toBeInTheDocument();
  });

  it("MRR parcial não se compara com a meta", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_registrados: 2 }, {}, { valor: "9000.00", contratos: 2 }));
    render(<Receita />);
    await screen.findByText(/MRR parcial/);
    expect(screen.queryByText(/para a meta/)).toBeNull();
    expect(screen.queryByText(/Abaixo do alerta/)).toBeNull();
  });

  it("sem contrato nenhum, diz que ainda não há, não só mostra zero", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr());
    render(<Receita />);
    expect(await screen.findByText(/nenhum contrato registrado ainda/i)).toBeInTheDocument();
  });

  it("NRR e GRR sem base dizem não calculável, nunca 0%", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr());
    render(<Receita />);
    await screen.findByText(/MRR parcial/);
    const linha = screen.getByText("NRR").closest("p")!;
    expect(linha).toHaveTextContent(/NRR não calculável/);
    expect(linha).toHaveTextContent(/GRR não calculável/);
    expect(linha).not.toHaveTextContent("0,0%");
  });

  it("mostra o movimento com churn separado por quem decidiu", async () => {
    vi.mocked(api.mrr).mockResolvedValue(
      mrr({ contratos_registrados: 3 },
        { mrr_inicio: "4000.00", churn_cliente: "1000.00", churn_criterio: "500.00", churn: "1500.00", mrr_fim: "2500.00", nrr: "62.5", grr: "62.5" },
        { valor: "2500.00", contratos: 1 }),
    );
    render(<Receita />);
    expect(await screen.findByText(/decidido pelo cliente/)).toBeInTheDocument();
    expect(screen.getByText(/decidida pela Critério/)).toBeInTheDocument();
    expect(screen.getByText(/− R\$\s*1\.000,00/)).toBeInTheDocument();
    expect(screen.getByText(/− R\$\s*500,00/)).toBeInTheDocument();
    const linha = screen.getByText("NRR").closest("p")!;
    expect(linha).toHaveTextContent(/NRR\s*62,5%/);
    expect(linha).toHaveTextContent(/GRR\s*62,5%/);
  });

  it("avisa de contrato sem preço mensal que ficou de fora e de suspenso à parte", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_registrados: 3 }, {}, { valor: "1000.00", contratos: 1, sem_preco_mensal: 1, suspenso_valor: "500.00", suspenso_contratos: 1 }));
    render(<Receita />);
    expect(await screen.findByText(/sem preço mensal ficou de fora/)).toBeInTheDocument();
    expect(screen.getByText(/1 suspenso/)).toBeInTheDocument();
  });

  it("a lista de churn traz razão social, CNPJ, grupo, honorário, datas, quem solicitou, motivo e MRR (18/12/2026)", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_registrados: 1 }));
    vi.mocked(api.itensDoMovimento).mockResolvedValue({
      de: "2026-09-01", ate: "2026-09-25", itens: [], churn_anunciado: [{
        categoria: "churn_cliente", grupo_id: 7, grupo: "Grupo Exemplo", contrato_id: 3, escopo: "Contábil", valor: "2600.00",
        anuncio: "2026-03-15", saida: "2026-04-30", motivo: "Preço", iniciativa: "Cliente",
        razao_social: "Exemplo Comércio Ltda", cnpj: "12.345.678/0001-90", honorario_mensal: "2400.00",
      }],
    });
    render(<Receita />);
    const linha = (await screen.findByText("Motivos de churn")).closest("p")!;
    fireEvent.click(within(linha).getByRole("button", { name: /ver composição/i }));
    const tabela = await screen.findByRole("table", { name: "Encerramentos anunciados por motivo" });
    const cabecalho = Array.from(tabela.querySelectorAll("thead th")).map((th) => th.textContent?.replace(/[▸▾▶▼▲⇅]/g, "").trim());
    expect(cabecalho).toEqual(["Razão Social", "CNPJ", "Grupo", "Escopo", "Honorário mensal", "Anúncio", "Saída efetiva", "Quem solicitou", "Motivo", "MRR"]);
    const celulas = Array.from(tabela.querySelectorAll("tbody tr:first-child td")).map((td) => td.textContent?.trim());
    expect(celulas).toEqual(["Exemplo Comércio Ltda", "12.345.678/0001-90", "Grupo Exemplo", "Contábil", expect.stringMatching(/R\$\s*2\.400,00/),
      "15/03/2026", "30/04/2026", "Cliente", "Preço", expect.stringMatching(/R\$\s*2\.600,00/)]);
  });

  it("contrato sem escopo aparece como não informado na lista de churn", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_registrados: 1 }));
    vi.mocked(api.itensDoMovimento).mockResolvedValue({
      de: "2026-09-01", ate: "2026-09-25", itens: [], churn_anunciado: [{
        categoria: "churn_criterio", grupo_id: 8, grupo: "Modelo", contrato_id: 4, escopo: null, valor: "1300.00",
        anuncio: "2026-06-01", saida: "2026-06-30", motivo: "Inadimplência", iniciativa: "Critério",
        razao_social: "Modelo Serviços S.A.", cnpj: "98.765.432/0001-10", honorario_mensal: "1200.00",
      }],
    });
    render(<Receita />);
    const linha = (await screen.findByText("Motivos de churn")).closest("p")!;
    fireEvent.click(within(linha).getByRole("button", { name: /ver composição/i }));
    const tabela = await screen.findByRole("table", { name: "Encerramentos anunciados por motivo" });
    expect(within(tabela).getByText("não informado")).toBeInTheDocument();
  });

  it("trocar o período refaz a consulta com o novo início", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr());
    render(<Receita />);
    await screen.findByText(/MRR parcial/);
    fireEvent.change(screen.getByLabelText("Período"), { target: { value: "ano" } });
    await waitFor(() => expect(api.mrr).toHaveBeenLastCalledWith(inicioDoPeriodo("ano")));
  });
});

describe("inicioDoPeriodo", () => {
  const hoje = new Date(2026, 8, 25); // 25/09/2026
  it("mês: dia 1 do mês", () => expect(inicioDoPeriodo("mes", hoje)).toBe("2026-09-01"));
  it("trimestre: dia 1 de dois meses antes", () => expect(inicioDoPeriodo("trimestre", hoje)).toBe("2026-07-01"));
  it("ano: 1º de janeiro", () => expect(inicioDoPeriodo("ano", hoje)).toBe("2026-01-01"));
  it("trimestre cruza o ano sem quebrar", () => expect(inicioDoPeriodo("trimestre", new Date(2026, 0, 10))).toBe("2025-11-01"));

  it("diz quantos líquidos entraram com o imposto e quantos estão sem bruto/líquido", async () => {
    vi.mocked(api.mrr).mockResolvedValue(mrr({ contratos_liquidos: 3, contratos_sem_base: 1 }));
    render(<Receita />);
    expect(await screen.findByText(/Somado em bruto: 3 contratos líquidos entraram com o imposto de 11% · ⚠ 1 sem bruto ou líquido informado, somado como está/))
      .toBeInTheDocument();
  });
});
