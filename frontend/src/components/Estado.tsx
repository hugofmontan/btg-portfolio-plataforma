import type { ReactNode } from "react";
import type { ApiError } from "../api";

type Props =
  | { tipo: "vazio"; mensagem?: string }
  | { tipo: "carregando"; mensagem?: string }
  | { tipo: "erro"; erro: ApiError; titulo?: string }
  | { tipo: "alerta"; titulo?: string; children: ReactNode };

/** Estados de tela: vazio, carregando, erro e alerta (não bloqueante). */
export function Estado(props: Props) {
  switch (props.tipo) {
    case "vazio":
      return (
        <div className="estado">
          <div className="estado-icone-vazio" aria-hidden="true" />
          <div>{props.mensagem ?? "Informe a carteira e clique em Gerar fronteira"}</div>
        </div>
      );
    case "carregando":
      return (
        <div className="estado" role="status" aria-live="polite">
          <div className="spinner" aria-hidden="true" />
          <div>{props.mensagem ?? "Carregando…"}</div>
        </div>
      );
    case "erro":
      return (
        <div className="estado-erro" role="alert">
          <h3>{props.titulo ?? "Não foi possível concluir o pedido"}</h3>
          <code className="codigo">{props.erro.code}</code>
          <p>{props.erro.message}</p>
        </div>
      );
    case "alerta":
      return (
        <div className="faixa-alerta" role="status">
          {props.titulo && <strong>{props.titulo}</strong>}
          {props.children}
        </div>
      );
  }
}
