/**
 * Confirmação de "Excluir parceiro" (01/12/2026, amostra aprovada por Karine): abre do botão no rodapé do
 * painel do parceiro, diz o que sai junto (follow-ups) e o que fica (as oportunidades indicadas, sem apontar
 * para ele), pede o motivo e só então libera "Excluir de vez". Parceiro com fee não se exclui.
 */
import { useEffect, useState } from "react";
import { api } from "../api/cliente";
import type { ExclusaoDoParceiro, ParceiroDetalhe } from "../api/tipos";
import { Modal } from "./Modal";

const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;

export function ExclusaoDeParceiro({
  parceiro,
  aoFechar,
  aoExcluir,
}: {
  parceiro: ParceiroDetalhe;
  aoFechar: () => void;
  aoExcluir: () => void;
}) {
  const [exclusao, definirExclusao] = useState<ExclusaoDoParceiro | null>(null);
  const [motivo, definirMotivo] = useState("");
  const [excluindo, definirExcluindo] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);

  useEffect(() => {
    api.exclusaoDoParceiro(parceiro.id).then(definirExclusao, (falha) =>
      definirErro(falha instanceof Error ? falha.message : "Falha ao conferir o parceiro."),
    );
  }, [parceiro.id]);

  const confirmar = async () => {
    definirExcluindo(true);
    definirErro(null);
    try {
      await api.excluirParceiro(parceiro.id, motivo.trim());
      aoExcluir();
    } catch (falha) {
      definirErro(falha instanceof Error ? falha.message : "Falha ao excluir.");
      definirExcluindo(false);
    }
  };

  const temFee = (exclusao?.fees ?? 0) > 0;

  return (
    <Modal
      titulo="Excluir parceiro"
      subtitulo={[parceiro.nome, parceiro.tipo_pessoa].filter(Boolean).join(" · ")}
      aoFechar={aoFechar}
      rodape={
        <div className="exclusao-acoes" style={{ flex: 1 }}>
          <button type="button" className="botao botao-secundario" onClick={aoFechar} disabled={excluindo}>
            Cancelar
          </button>
          <button
            type="button"
            className="botao botao-perigo"
            onClick={confirmar}
            disabled={excluindo || !exclusao || temFee || !motivo.trim()}
          >
            {excluindo ? "Excluindo…" : "Excluir de vez"}
          </button>
        </div>
      }
    >
      <div className="exclusao-caixa" role="group" aria-label="Confirmar exclusão">
        <strong className="exclusao-titulo">⚠ Excluir o parceiro “{parceiro.nome}”?</strong>
        {!exclusao && !erro && <p>Conferindo o que sai junto…</p>}
        {exclusao && temFee && (
          <p role="alert" className="exclusao-erro">
            Este parceiro tem fee registrado e não pode ser excluído.
          </p>
        )}
        {exclusao && !temFee && (
          <>
            <p>
              {exclusao.follow_ups ? (
                <>Sai junto: <b>{plural(exclusao.follow_ups, "follow-up registrado", "follow-ups registrados")}</b>.</>
              ) : (
                "Sai só o parceiro: ele não tem follow-up registrado."
              )}
            </p>
            {exclusao.indicacoes > 0 && (
              <p>
                Ficam, sem apontar para ele:{" "}
                <b>{plural(exclusao.indicacoes, "oportunidade indicada", "oportunidades indicadas")}</b> (o texto do
                canal continua como estava).
              </p>
            )}
          </>
        )}
        {!temFee && (
          <>
            <p>Fica registrado no Histórico de alterações quem excluiu, quando e o motivo. Não dá para desfazer.</p>
            <label className="campo-rotulo" htmlFor="motivo-da-exclusao-do-parceiro">Motivo (obrigatório)</label>
            <textarea
              id="motivo-da-exclusao-do-parceiro"
              className="entrada"
              rows={2}
              maxLength={1000}
              value={motivo}
              onChange={(ev) => definirMotivo(ev.target.value)}
            />
          </>
        )}
        {erro && <p role="alert" className="exclusao-erro">⚠ {erro}</p>}
      </div>
    </Modal>
  );
}
