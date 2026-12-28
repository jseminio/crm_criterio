import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/cliente";
import type { KpisDaLideranca as Kpis } from "../api/tipos";
import { KpisDaLideranca, proximosMeses, ultimosMeses } from "./KpisDaLideranca";
import { ProvedorDeCards } from "./AberturaDeCard";

vi.mock("../api/cliente", async () => {
  const real = await vi.importActual<typeof import("../api/cliente")>("../api/cliente");
  return { ...real, api: { kpisDaLideranca: vi.fn(), baixarPendenciasDeCadastro: vi.fn().mockResolvedValue(undefined),
    grupo: vi.fn(), oportunidades: vi.fn(), grupos: vi.fn(), lacunas: vi.fn() } };
});

const kpi = (chave: string, titulo: string, extra: object = {}) => ({
  chave, titulo, valor: null, unidade: "%", resumo: "", falta: [], meta: null, extras: {}, itens: [],
  explicacao: `Como se calcula o ${titulo}`, ...extra,
});

const KPIS: Kpis = {
  mes: "2026-10", de: "2026-10-01", ate: "2026-10-09",
  kpis: [
    kpi("mrr_novo", "MRR novo no mês", { valor: "12172.29", unidade: "R$", resumo: "1 contrato(s) recorrente(s)",
      itens: [{ grupo: "Mainô", detalhe: "BPO Contábil", valor: "12172.29", entra: true }] }),
    kpi("consultoria", "Consultoria vendida no mês", { valor: "27500.00", unidade: "R$",
      resumo: "2 serviço(s) pontual(is) aceito(s) no mês · 2 grupo(s)",
      extras: { novos: "3500.00", novos_qtd: 1, clientes: "24000.00", clientes_qtd: 1, ano: "37500.00", ano_qtd: 3 },
      itens: [
        { grupo: "Antigo", detalhe: "Consultoria · aceite em 08/10", valor: "24000.00", entra: true, secao: "Já era cliente" },
        { grupo: "Estreante", detalhe: "Legalização Empresarial · aceite em 12/10", valor: "3500.00", entra: true, secao: "Cliente novo" },
      ] }),
    kpi("ticket", "Ticket médio mensal", { valor: "12172.29", unidade: "R$",
      extras: { mes_por_grupo: "12172.29", mes_por_cnpj: "12172.29", mes_grupos: 1, mes_cnpjs: 1,
        ano_por_grupo: "5872.66", ano_mediana_por_grupo: "3141.67", ano_por_cnpj: "5220.14", ano_mediana_por_cnpj: "3629.17" } }),
    kpi("upsell", "Upsell sobre o MRR", { valor: "11.9", meta: "10% do MRR do mês anterior",
      extras: { recorrente: "0.00", recorrente_pct: "0.0", nao_recorrente: "31850.00", nao_recorrente_pct: "11.9" },
      falta: ["Nenhum aditivo ou expansão registrado no mês (Contratos › eventos)"] }),
    kpi("churn", "Churn da base no ano", { valor: "10.0", falta: ["Os clientes perdidos em 2025, para o baseline"],
      resumo: "Base de 31/12/2025 · no mês: 1 grupo(s) · R$ 4.875,00/mês",
      extras: { grupos: 2, grupos_perdidos: 1, grupos_perdidos_no_mes: 1, mrr_de_partida: "79916.67", mrr_perdido: "4875.00",
        faturamento_pct: "6.1", mrr_perdido_no_mes: "4875.00" },
      itens: [
        { grupo: "IMND", detalhe: "anunciou em 08/10/2026 · sai em 30/11/2026 · no mês", valor: "4875.00", entra: true,
          secao: "Base de 31/12/2025 que saiu em 2026" },
        { grupo: "Inbel", detalhe: "na base de 31/12/2025", valor: "75041.67", entra: false, secao: "Os demais clientes da base" },
      ] }),
    kpi("churn_novos", "Churn de quem entrou em 2026", { valor: "11.1", resumo: "Entraram em 2026 · no mês: 0 grupo(s) · R$ 0,00/mês",
      extras: { grupos: 9, grupos_perdidos: 1, grupos_perdidos_no_mes: 0, mrr_de_partida: "59900.00", mrr_perdido: "7458.33",
        faturamento_pct: "12.5", tempo_medio_meses: "1.3" },
      itens: [{ grupo: "SENTIRE", detalhe: "entrou em 05/2026 · anunciou em 14/08/2026 · sai em 13/10/2026", valor: "7458.33",
        entra: true, secao: "Entraram e saíram em 2026" }] }),
    kpi("cobertura", "Cobertura de relacionamento", { valor: null }),
    kpi("integralidade", "Integralidade do cadastro", { valor: "40.0", resumo: "Novos: criados desde 14/10/2026 · Passado: até a véspera",
      meta: "Novos: zero obrigatório em falta · Passado: diminuir",
      extras: { novos_pendencias: 12, novos_obrigatorios: 4, novos_pontos_devidos: 40, passado_pendencias: 868,
        passado_obrigatorios: 205, passado_pct: "22.0", passado_retrato: 880, passado_retrato_em: "2026-10-15",
        passado_consertadas: 12, corte: "2026-10-14", passado_oportunidade: 303, passado_contrato: 127, passado_encerramento: 2,
        passado_cliente: 72, passado_empresa: 150, passado_contato: 214 },
      itens: [
        { grupo: "Contrato · Cliente X · BPO Contábil", detalhe: "! Bruto ou líquido, Signatário", valor: "0", entra: true,
          secao: "Novos · KN", corte: "Novos", cadastro: "Contrato", responsavel: "KN",
          faltam: [{ campo: "Bruto ou líquido", obrigatorio: true }, { campo: "Signatário", obrigatorio: false }] },
        { grupo: "Empresa · Antiga Ltda", detalhe: "Regime tributário", valor: "0", entra: true,
          secao: "Passado · Sem responsável", corte: "Passado", cadastro: "Empresa", responsavel: "Sem responsável",
          faltam: [{ campo: "Regime tributário", obrigatorio: false }] },
      ] }),
  ],
};

describe("KPIs da liderança (09/10/2026)", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(api.kpisDaLideranca).mockResolvedValue(KPIS);
  });

  it("mostra os seis, com sem dado e o que falta", async () => {
    render(<KpisDaLideranca />);
    expect(await screen.findByText("MRR novo no mês")).toBeInTheDocument();
    expect(screen.getAllByText("R$ 12.172,29").length).toBeGreaterThan(0);
    expect(screen.getByText("11,9%")).toBeInTheDocument();
    expect(screen.getByText("sem dado")).toBeInTheDocument();
    expect(screen.getByText(/Falta: Os clientes perdidos em 2025/)).toBeInTheDocument();
    expect(screen.getByText(/Não recorrente:/)).toBeInTheDocument();
    expect(screen.getByText(/No ano: por grupo/)).toBeInTheDocument();
  });

  it("a consultoria vendida no mês mostra o total, cliente novo × já era cliente e o ano (02/12/2026)", async () => {
    render(<KpisDaLideranca />);
    expect(await screen.findByText("Consultoria vendida no mês")).toBeInTheDocument();
    expect(screen.getAllByText("R$ 27.500,00").length).toBeGreaterThan(0);
    expect(screen.getByText(/Cliente novo:/)).toHaveTextContent("Cliente novo: R$ 3.500,00 (1)");
    expect(screen.getByText(/Já era cliente:/)).toHaveTextContent("Já era cliente: R$ 24.000,00 (1)");
    expect(screen.getByText((_, el) => el?.tagName === "P" && /^No ano: R\$/.test(el.textContent?.replace(/\s+/g, " ") ?? "")))
      .toHaveTextContent("No ano: R$ 37.500,00 (3 serviço(s))");
  });

  it("MRR novo e consultoria mostram o líquido no card e as colunas líquido e bruto na composição (28/12/2026)", async () => {
    vi.mocked(api.kpisDaLideranca).mockResolvedValue({ ...KPIS, kpis: [
      kpi("mrr_novo", "MRR novo no mês", { valor: "3030.89", unidade: "R$", extras: { liquido: "2697.50" }, itens: [
        { grupo: "Cliente X", detalhe: "BPO Contábil", valor: "1947.56", liquido: "1733.33", entra: true },
        { grupo: "Cliente Y", detalhe: "BPO Fiscal", valor: "1083.33", liquido: "964.17", entra: true },
      ] }),
      KPIS.kpis.find((k) => k.chave === "ticket")!,
    ] });
    render(<KpisDaLideranca />);
    const card = (await screen.findByText("MRR novo no mês")).closest("section")!;
    expect(within(card).getByText(/^Líquido:/)).toHaveTextContent("Líquido: R$ 2.697,50");
    fireEvent.click(within(card).getByRole("button", { name: "Ver composição (2)" }));
    const tabela = within(await screen.findByRole("dialog", { name: "MRR novo no mês" })).getByRole("table");
    expect(within(tabela).getAllByRole("columnheader").map((c) => c.textContent?.replace(/[^\p{L} ]/gu, "").trim()))
      .toEqual(["Cliente", "O quê", "Valor líquido", "Valor bruto"]);
    const linhas = within(tabela).getAllByRole("row").map((l) => Array.from(l.querySelectorAll("td")).map((c) => c.textContent));
    expect(linhas[1]).toEqual(["Cliente X", "BPO Contábil", "R$ 1.733,33", "R$ 1.947,56"].map((t) => t.replace("R$ ", "R$\u00a0")));
    expect(linhas[3]).toEqual(["Total", "", "R$\u00a02.697,50", "R$\u00a03.030,89"]);
  });

  it("KPI sem líquido segue com uma coluna de valor só", async () => {
    render(<KpisDaLideranca />);
    const churn = (await screen.findByText("Churn da base no ano")).closest("section")!;
    fireEvent.click(within(churn).getByRole("button", { name: /Ver composição/ }));
    const painel = await screen.findByRole("dialog", { name: "Churn da base no ano" });
    expect(within(painel).queryByText(/Valor líquido|Valor bruto/)).toBeNull();
    expect(within(churn).queryByText(/^Líquido:/)).toBeNull();
  });

  it("o churn mostra, no mesmo card, grupos e faturamento, da base e de quem entrou no ano (13/10/2026)", async () => {
    render(<KpisDaLideranca />);
    const churn = (await screen.findByText("Churn da base no ano")).closest("section")!;
    const [grupos, faturamento] = Array.from(churn.querySelectorAll(".ind-valores-item"));
    expect(grupos).toHaveTextContent("Por grupos10,0%1 de 2 grupos");
    expect(faturamento).toHaveTextContent("Por faturamento6,1%R$ 4.875,00 de R$ 79.916,67/mês");
    const novos = screen.getByText("Churn de quem entrou em 2026").closest("section")!;
    expect(within(novos).getByText("11,1%")).toBeInTheDocument();
    expect(within(novos).getByText("12,5%")).toBeInTheDocument();
    expect(within(novos).getByText(/Tempo médio como cliente: 1,3 meses/)).toBeInTheDocument();
  });

  it("integralidade em dois cortes: Novos em %, Passado em faltam e consertadas, e a lista com filtros", async () => {
    render(<KpisDaLideranca />);
    const card = (await screen.findByText("Integralidade do cadastro")).closest("section")!;
    const [novos, passado] = Array.from(card.querySelectorAll(".ind-valores-item"));
    expect(novos).toHaveTextContent("Novos · desde 14/10/202640,0%12 pendência(s) · 4 obrigatória(s)");
    expect(passado).toHaveTextContent("Passado · faltam868205 obrigatória(s) · já consertadas: 12");
    const barras = within(card).getByRole("list", { name: "Passado: pendências por cadastro" });
    expect(within(barras).getAllByRole("listitem")[0]).toHaveTextContent("Oportunidade303");
    fireEvent.click(within(card).getByRole("button", { name: /Ver composição/ }));
    const painel = await screen.findByRole("dialog", { name: "Integralidade do cadastro" });
    expect(within(painel).getByRole("status")).toHaveTextContent("2 registro(s) · 3 campo(s) em falta");
    expect(within(painel).getByText("! Bruto ou líquido")).toHaveAttribute("title", "Obrigatório (vale 2)");
    fireEvent.change(within(painel).getByLabelText("Corte"), { target: { value: "Passado" } });
    expect(within(painel).getByRole("status")).toHaveTextContent("1 registro(s) · 1 campo(s) em falta");
    fireEvent.change(within(painel).getByLabelText("Nível"), { target: { value: "obrigatorio" } });
    expect(within(painel).getByText("Nada em falta com estes filtros.")).toBeInTheDocument();
    vi.mocked(api.baixarPendenciasDeCadastro).mockResolvedValue(undefined);
    fireEvent.click(within(painel).getByRole("button", { name: "Baixar planilha" }));
    expect(api.baixarPendenciasDeCadastro).toHaveBeenCalledWith("Passado");
  });

  it("nenhum indicador tem número na frente do nome", async () => {
    render(<KpisDaLideranca />);
    await screen.findByText("MRR novo no mês");
    const titulos = Array.from(document.querySelectorAll(".ind-rotulo")).map((t) => t.textContent);
    expect(titulos.every((t) => !/^\d/.test(t ?? ""))).toBe(true);
  });

  it("cada KPI tem a explicação ao passar o mouse, no padrão dos indicadores", async () => {
    render(<KpisDaLideranca />);
    const card = (await screen.findByText("MRR novo no mês")).closest("section")!;
    const janela = document.getElementById(card.getAttribute("aria-describedby")!)!;
    expect(janela).toHaveAttribute("role", "tooltip");
    expect(janela).toHaveTextContent("Como se calcula o MRR novo no mês");
  });

  it("Ver composição abre a lista com o total do card; o churn mostra a base à parte", async () => {
    render(<KpisDaLideranca />);
    const card = (await screen.findByText("MRR novo no mês")).closest("section")!;
    fireEvent.click(within(card).getByRole("button", { name: "Ver composição (1)" }));
    const painel = await screen.findByRole("dialog", { name: "MRR novo no mês" });
    expect(within(painel).getByText("Mainô")).toBeInTheDocument();
    expect(within(painel).getAllByText("R$ 12.172,29").length).toBeGreaterThan(1);
    fireEvent.keyDown(window, { key: "Escape" });
    const churn = screen.getByText("Churn da base no ano").closest("section")!;
    fireEvent.click(within(churn).getByRole("button", { name: /Ver composição/ }));
    const p2 = await screen.findByRole("dialog", { name: "Churn da base no ano" });
    expect(within(p2).getByText("Base de 31/12/2025 que saiu em 2026 (1)")).toBeInTheDocument();
    expect(within(p2).getByText(/Os demais clientes da base \(1\)/)).toBeInTheDocument();
    expect(within(p2).getByText("IMND")).toBeInTheDocument();
    expect(within(p2).getAllByText("R$ 4.875,00").length).toBe(2);  // a linha e o total da seção que entra
  });

  it("troca o mês", async () => {
    render(<KpisDaLideranca />);
    await screen.findByText("MRR novo no mês");
    const anterior = ultimosMeses()[1];
    await userEvent.selectOptions(screen.getByLabelText("Mês dos KPIs"), anterior.valor);
    expect(api.kpisDaLideranca).toHaveBeenLastCalledWith(anterior.valor);
  });

  it("em dezembro de 2026 a previsão é o ano de 2027 inteiro", () => {
    const meses = proximosMeses(new Date(2026, 11, 28)).map((m) => m.rotulo);
    expect(meses).toHaveLength(12);
    expect(meses[0]).toBe("janeiro de 2027");
    expect(meses[11]).toBe("dezembro de 2027");
  });

  it("abre no mês atual; no mês futuro avisa que é previsão e mostra só os KPIs que vieram", async () => {
    vi.mocked(api.kpisDaLideranca).mockImplementation(async (mes) => (mes > ultimosMeses()[0].valor
      ? { ...KPIS, mes, previsao: true, kpis: KPIS.kpis.filter((k) => k.chave === "mrr_novo") } : KPIS));
    render(<KpisDaLideranca />);
    await screen.findByText("Churn da base no ano");
    const lista = screen.getByLabelText("Mês dos KPIs");
    expect(lista).toHaveValue(ultimosMeses()[0].valor);
    expect(screen.queryByText(/o mês ainda não começou/)).toBeNull();
    const seguinte = proximosMeses()[0];
    await userEvent.selectOptions(lista, within(within(lista).getByRole("group", { name: "Previsão" })).getByText(seguinte.rotulo));
    expect(api.kpisDaLideranca).toHaveBeenLastCalledWith(seguinte.valor);
    expect(await screen.findByText(/o mês ainda não começou/)).toBeInTheDocument();
    expect(screen.getByText("MRR novo no mês")).toBeInTheDocument();
    expect(screen.queryByText("Churn da base no ano")).toBeNull();
  });

  it("o nome do cliente na composição abre o card; na integralidade, o campo em falta abre o card já nele (18/10/2026)", async () => {
    const comIds: Kpis = { ...KPIS, kpis: KPIS.kpis.map((k) => (k.chave === "mrr_novo"
      ? { ...k, itens: k.itens.map((i) => ({ ...i, grupo_id: 4 })) }
      : k.chave === "integralidade"
        ? { ...k, itens: [{ grupo: "Cliente · Cliente X", detalhe: "! Responsável de CS", valor: "0", entra: true, secao: "Novos · KN",
          corte: "Novos", cadastro: "Cliente", responsavel: "KN", grupo_id: 4, registro_id: 4, empresa_id: null, contrato_id: null,
          faltam: [{ campo: "Responsável de CS", obrigatorio: true, chave: "responsavel_cs" }] }] }
        : k)) };
    vi.mocked(api.kpisDaLideranca).mockResolvedValue(comIds);
    vi.mocked(api.grupo).mockResolvedValue({ id: 4, nome: "Cliente X", situacao: "Cliente", origem: "Carga 2026",
      responsavel_cs: null, observacao: null, data_entrada: null, fundido_em_id: null, quantas_oportunidades: 0 });
    vi.mocked(api.oportunidades).mockResolvedValue({ total: 0, itens: [] });
    vi.mocked(api.grupos).mockResolvedValue({ total: 0, itens: [] });
    vi.mocked(api.lacunas).mockResolvedValue([{ cadastro: "Cliente", registro_id: 4, registro: "Cliente X",
      campo: "Responsável de CS", chave: "responsavel_cs", obrigatorio: true, grupo_id: 4, empresa_id: null, contrato_id: null }]);
    render(<ProvedorDeCards listas={null}><KpisDaLideranca /></ProvedorDeCards>);
    const mrr = (await screen.findByText("MRR novo no mês")).closest("section")!;
    fireEvent.click(within(mrr).getByRole("button", { name: "Ver composição (1)" }));
    fireEvent.click(await screen.findByRole("button", { name: "Mainô" }));
    expect(await screen.findByRole("dialog", { name: "Cliente X" })).toBeInTheDocument();
    expect(api.grupo).toHaveBeenCalledWith(4);
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Cliente X" })).toBeNull();
    expect(screen.getByRole("dialog", { name: "MRR novo no mês" })).toBeInTheDocument();  // a composição continua aberta
    await waitFor(() => expect(api.kpisDaLideranca).toHaveBeenCalledTimes(2));  // e se atualiza
    fireEvent.keyDown(document.body, { key: "Escape" });

    const integralidade = screen.getByText("Integralidade do cadastro").closest("section")!;
    fireEvent.click(within(integralidade).getByRole("button", { name: /Ver composição/ }));
    const lista = await screen.findByRole("dialog", { name: "Integralidade do cadastro" });
    fireEvent.click(within(lista).getByRole("button", { name: /! Responsável de CS/ }));
    const card = await screen.findByRole("dialog", { name: "Cliente X" });
    // O card do cliente abre com o formulário e o campo em falta marcado.
    expect(await within(card).findByLabelText("Responsável CS")).toBeInTheDocument();
    expect(within(card).getByLabelText("Responsável CS").closest(".campo-bloco")).toHaveClass("lacuna-obrigatoria");
  });
});
