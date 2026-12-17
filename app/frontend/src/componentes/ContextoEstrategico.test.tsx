import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { baixarArquivo, ErroDaApi } from "../api/cliente";
import { ContextoEstrategico } from "./ContextoEstrategico";

vi.mock("../api/cliente", async () => {
  const real = await vi.importActual<typeof import("../api/cliente")>("../api/cliente");
  return { ...real, baixarArquivo: vi.fn() };
});

const HOJE = new Date(2026, 11, 17);

describe("Contexto para o planejamento estratégico (17/12/2026)", () => {
  beforeEach(() => vi.resetAllMocks());

  it("baixa o Markdown do ano até o mês atual, sem nomes por padrão", async () => {
    vi.mocked(baixarArquivo).mockResolvedValue();
    render(<ContextoEstrategico hoje={HOJE} />);
    expect(screen.getByLabelText("Até o mês")).toHaveValue("12");
    expect(screen.getByLabelText(/Incluir os nomes/)).not.toBeChecked();
    await userEvent.click(screen.getByRole("button", { name: /Baixar Markdown/ }));
    expect(baixarArquivo).toHaveBeenCalledWith(
      "/api/inteligencia/contexto-estrategico?ate=2026-12&ano=2026&com_nomes=false", "contexto-crm-2026-ate-2026-12.md");
  });

  it("com nomes e até outro mês", async () => {
    vi.mocked(baixarArquivo).mockResolvedValue();
    render(<ContextoEstrategico hoje={HOJE} />);
    await userEvent.selectOptions(screen.getByLabelText("Até o mês"), "6");
    await userEvent.click(screen.getByLabelText(/Incluir os nomes/));
    await userEvent.click(screen.getByRole("button", { name: /Baixar Markdown/ }));
    expect(vi.mocked(baixarArquivo).mock.calls[0][0]).toBe(
      "/api/inteligencia/contexto-estrategico?ate=2026-06&ano=2026&com_nomes=true");
  });

  it("no ano corrente, só os meses que já começaram; no ano anterior, o ano inteiro", async () => {
    render(<ContextoEstrategico hoje={new Date(2026, 2, 10)} />);
    expect(screen.getByLabelText("Até o mês").querySelectorAll("option")).toHaveLength(3);
    await userEvent.selectOptions(screen.getByLabelText("Ano"), "2025");
    expect(screen.getByLabelText("Até o mês").querySelectorAll("option")).toHaveLength(12);
    expect(screen.getByLabelText("Até o mês")).toHaveValue("12");
  });

  it("mostra a falha com sinal e texto", async () => {
    vi.mocked(baixarArquivo).mockRejectedValue(new ErroDaApi(403, "o contexto para o planejamento é só do Administrador"));
    render(<ContextoEstrategico hoje={HOJE} />);
    await userEvent.click(screen.getByRole("button", { name: /Baixar Markdown/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("✗ o contexto para o planejamento é só do Administrador");
  });
});
