import type { FormEvent } from "react";
import { nomeClasse, ORDEM_CLASSES, type MapaClasses } from "../classes";
import { num, pct } from "../format";
import {
  MSG_CARTEIRA,
  pesosIguais,
  resumoCarteira,
  somaPct,
  type ParametrosForm,
} from "../parametros";
import type { Papel, PerfisResposta, Serie } from "../types";

/** "S&P BRL" -> "S-P-BRL", para usar em id de input. */
function idSeguro(nome: string): string {
  return nome.replace(/[^A-Za-z0-9_-]+/g, "-");
}

export function SeloPapel({ papel }: { papel: Papel }) {
  if (papel === "fia")
    return (
      <span className="selo selo-fia" title="Fundo de ações, gestão ativa (renda variável Brasil)">
        FIA
      </span>
    );
  if (papel === "classe_e_rf")
    return (
      <span className="selo selo-rf" title="Classe de ativo e taxa livre de risco">
        r_f
      </span>
    );
  if (papel === "referencia")
    return (
      <span className="selo selo-breve" title="Série só de referência: não entra na simulação">
        só referência
      </span>
    );
  return null;
}

/** Pesos da sugerida no formato do formulário (% com até 1 casa; vazio = 0). */
function pesosDaSugerida(pesos: Record<string, number>, ordem: string[]): Record<string, string> {
  return Object.fromEntries(
    ordem.map((a) => {
      const w = pesos[a] ?? 0;
      return [a, w > 0 ? String(Math.round(w * 1000) / 10) : ""];
    }),
  );
}

/**
 * Carteira de exemplo com fronteira "saudável" (03/12/2026): um só ativo de caixa (CDI e IDA DI juntos fazem
 * um traço vertical e uma quina na variância mínima) e IBOV em vez de S&P BRL (que deixa a fronteira reta).
 * No motor: vol 5,37%, Sharpe 0,26, 91% da nuvem (±5 p.p., piso 10%) no regime do P4, 0,13 p.p. abaixo da fronteira.
 */
const EXEMPLO_FRONTEIRA = {
  perfil: "P4",
  pesos: { "IMA-B5": 0.325, "IDA IPCA": 0.375, "IDA DI": 0.1, IHFA: 0.1, IBOV: 0.1 } as Record<string, number>,
};

interface Props {
  series: Serie[];
  /** GET /perfis (nomes das classes); null enquanto carrega ou se falhou */
  perfis: PerfisResposta | null;
  /** série -> classe do BTG (da API ou o mapa padrão) */
  classes: MapaClasses;
  valores: ParametrosForm;
  aoMudar: (v: ParametrosForm) => void;
  aoGerar: () => void;
  carregando: boolean;
  problemas: string[];
  /** chamado com o perfil quando o gestor carrega uma carteira sugerida */
  aoAplicarSugerida?: (perfil: string) => void;
}

/** Coluna 1: a carteira (um peso por série, agrupada por classe do BTG) e o botão que gera a fronteira. */
export function PainelControle({
  series,
  perfis,
  classes,
  valores,
  aoMudar,
  aoGerar,
  carregando,
  problemas,
  aoAplicarSugerida,
}: Props) {
  const mudar = (parcial: Partial<ParametrosForm>) => aoMudar({ ...valores, ...parcial });
  const ordem = series.map((s) => s.nome);
  const resumo = resumoCarteira(valores.pesosPct, ordem);
  const fecha = resumo.fecha && resumo.invalidos === 0;
  const vazios = Object.fromEntries(ordem.map((a) => [a, ""]));
  const bloqueado = carregando || problemas.length > 0;

  // grupos por classe do BTG, na ordem fixa; séries sem classe conhecida vão para o fim
  const grupos = ORDEM_CLASSES.map((id) => ({
    id: id as string,
    nome: nomeClasse(id, perfis),
    linhas: series.filter((s) => classes[s.nome] === id),
  })).filter((g) => g.linhas.length > 0);
  const semClasse = series.filter((s) => !classes[s.nome]);
  if (semClasse.length > 0) grupos.push({ id: "outras", nome: "Outras", linhas: semClasse });

  const sugeridas = perfis?.sugeridas?.carteiras ?? [];
  // a sugerida cujos pesos estão no formulário agora (some ao editar um peso)
  const sugeridaAtual =
    sugeridas.find((s) => {
      const alvo = pesosDaSugerida(s.pesos, ordem);
      return ordem.every((a) => (alvo[a] || "") === (valores.pesosPct[a] || ""));
    })?.perfil ?? null;
  const exemploAtual = ordem.every(
    (a) => (pesosDaSugerida(EXEMPLO_FRONTEIRA.pesos, ordem)[a] || "") === (valores.pesosPct[a] || ""),
  );

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    if (!bloqueado) aoGerar();
  };

  return (
    <form className="card" onSubmit={enviar} aria-label="Carteira" noValidate>
      <div className="carteira-cabecalho">
        <h2 className="card-titulo">Carteira</h2>
        <div className="links">
          <button
            type="button"
            className="link"
            onClick={() => mudar({ pesosPct: pesosIguais(ordem) })}
          >
            pesos iguais
          </button>
          <button type="button" className="link link-alerta" onClick={() => mudar({ pesosPct: vazios })}>
            zerar
          </button>
        </div>
      </div>

      {sugeridas.length > 0 && (
        <div className="sugeridas">
          <span className="rotulo-maiusculo" id="rotulo-sugeridas">
            Carteiras sugeridas por perfil
          </span>
          <div className="segmentado sugeridas-botoes" role="group" aria-labelledby="rotulo-sugeridas">
            {sugeridas.map((s) => (
              <button
                key={s.perfil}
                type="button"
                aria-pressed={sugeridaAtual === s.perfil}
                title={`Vol ${pct(s.volatilidade, 1)} · Sharpe ${num(s.sharpe, 2)} · ${pct(s.fracao_no_regime, 0)} da nuvem no regime`}
                onClick={() => {
                  mudar({ pesosPct: pesosDaSugerida(s.pesos, ordem) });
                  aoAplicarSugerida?.(s.perfil);
                }}
              >
                {s.perfil}
              </button>
            ))}
            <button
              type="button"
              aria-pressed={exemploAtual}
              title="Carteira P4 com fronteira suave: um só ativo de caixa e IBOV"
              onClick={() => {
                mudar({ pesosPct: pesosDaSugerida(EXEMPLO_FRONTEIRA.pesos, ordem) });
                aoAplicarSugerida?.(EXEMPLO_FRONTEIRA.perfil);
              }}
            >
              Exemplo
            </button>
          </div>
          <p className="ajuda">
            {exemploAtual
              ? "Exemplo P4: vol 5,4%, Sharpe 0,26, 91% da nuvem no regime; fronteira suave (um só ativo de caixa, IBOV no lugar do S&P BRL)."
              : sugeridaAtual
              ? (() => {
                  const s = sugeridas.find((x) => x.perfil === sugeridaAtual)!;
                  return `Sugerida ${s.perfil}: vol ${pct(s.volatilidade, 1)}, Sharpe ${num(s.sharpe, 2)}, ${pct(s.fracao_no_regime, 0)} da nuvem no regime do perfil.`;
                })()
              : "Cada uma tem a vol esperada do perfil e a nuvem de estresse dentro do regime dele."}
          </p>
        </div>
      )}

      <table className="carteira-tabela">
        <thead>
          <tr>
            <th scope="col">Série</th>
            <th scope="col">Peso</th>
          </tr>
        </thead>
        {grupos.map((g) => (
          <tbody key={g.id}>
            <tr className="carteira-grupo">
              <th scope="colgroup" colSpan={2}>
                <div className="carteira-grupo-linha">
                  <span>{g.nome}</span>
                  <span className="carteira-grupo-soma">
                    {num(somaPct(valores.pesosPct, g.linhas.map((s) => s.nome)), 1)}%
                  </span>
                </div>
              </th>
            </tr>
            {g.linhas.map((s) => {
              const id = `peso-${idSeguro(s.nome)}`;
              return (
                <tr key={s.nome}>
                  <th scope="row">
                    <label htmlFor={id} title={s.ticker}>
                      <span>{s.nome}</span>
                      <SeloPapel papel={s.papel} />
                    </label>
                  </th>
                  <td>
                    <div className="entrada-sufixo">
                      <input
                        id={id}
                        type="number"
                        step={0.5}
                        min={0}
                        inputMode="decimal"
                        placeholder="0"
                        value={valores.pesosPct[s.nome] ?? ""}
                        onChange={(e) =>
                          mudar({ pesosPct: { ...valores.pesosPct, [s.nome]: e.target.value } })
                        }
                      />
                      <span aria-hidden="true">%</span>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        ))}
        <tfoot>
          <tr className={fecha ? "soma-ok" : "soma-erro"}>
            <td colSpan={2}>
              <div className="carteira-soma" aria-live="polite">
                <span>Soma: {num(resumo.soma, 1)}%</span>
                {resumo.invalidos === 0 && !resumo.fecha && (
                  <span>
                    {resumo.soma < 100
                      ? `faltam ${num(100 - resumo.soma, 1)} p.p.`
                      : `sobram ${num(resumo.soma - 100, 1)} p.p.`}
                  </span>
                )}
              </div>
            </td>
          </tr>
        </tfoot>
      </table>

      <button type="submit" className="btn btn-primario" disabled={bloqueado}>
        {carregando ? "Gerando…" : "Gerar fronteira"}
      </button>
      {!carregando && problemas.length > 0 && (
        <p className="carteira-aviso" role="status">
          {problemas.includes(MSG_CARTEIRA) ? MSG_CARTEIRA : problemas[0]}
        </p>
      )}

      <details className="avancado">
        <summary>Opções avançadas</summary>

        <div className="campo">
          <label htmlFor="amplitude">Amplitude do estresse (p.p.)</label>
          <input
            id="amplitude"
            type="number"
            step={0.5}
            min={0}
            max={100}
            inputMode="decimal"
            value={valores.amplitudePp}
            onChange={(e) => mudar({ amplitudePp: e.target.value })}
          />
          <div className="atalhos" role="group" aria-label="Atalhos de amplitude">
            {["2", "5", "10", "20"].map((v) => (
              <button
                key={v}
                type="button"
                className="btn btn-pequeno btn-alternar"
                aria-pressed={Number(valores.amplitudePp.replace(",", ".")) === Number(v)}
                onClick={() => mudar({ amplitudePp: v })}
              >
                ±{v}
              </button>
            ))}
          </div>
        </div>

        <div className="campo">
          <label htmlFor="peso-minimo">Peso mínimo por ativo selecionado (%)</label>
          <input
            id="peso-minimo"
            type="number"
            step={5}
            min={0}
            max={100}
            inputMode="decimal"
            aria-describedby="peso-minimo-ajuda"
            value={valores.pesoMinimoPct}
            onChange={(e) => mudar({ pesoMinimoPct: e.target.value })}
          />
          <p id="peso-minimo-ajuda" className="ajuda">
            Todo ativo com peso recebe no mínimo este percentual na fronteira e na nuvem (se o
            peso informado for menor, vale o informado).
          </p>
        </div>

        <div className="linha-2">
          <div className="campo">
            <label htmlFor="n">Carteiras (n)</label>
            <input
              id="n"
              type="number"
              min={1}
              max={200000}
              step={1}
              value={valores.n}
              onChange={(e) => mudar({ n: e.target.value })}
            />
          </div>
          <div className="campo">
            <label htmlFor="semente">Semente</label>
            <input
              id="semente"
              type="number"
              min={0}
              step={1}
              value={valores.semente}
              placeholder="aleatória"
              onChange={(e) => mudar({ semente: e.target.value })}
            />
          </div>
        </div>
      </details>
    </form>
  );
}
