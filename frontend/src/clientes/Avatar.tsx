/** DEMO clientes: ilustração do cliente fictício (os mesmos traços do rascunho "opção A"). */

import { TRACOS_AVATAR, type DescritorAvatar } from "./avatares";

interface Props {
  /** null → só as iniciais do nome */
  descritor: DescritorAvatar | null;
  nome: string;
  /** lado em px */
  tamanho: number;
}

/** "Carlos Almeida" → "CA"; "Ana" → "A". */
function iniciais(nome: string): string {
  const partes = nome.trim().split(/\s+/).filter(Boolean);
  if (partes.length === 0) return "?";
  const primeira = partes[0][0];
  const ultima = partes.length > 1 ? partes[partes.length - 1][0] : "";
  return `${primeira}${ultima}`.toUpperCase();
}

export function Avatar({ descritor: d, nome, tamanho }: Props) {
  const rotulo = `Ilustração de ${nome}`;

  if (!d) {
    return (
      <svg viewBox="0 0 120 120" width={tamanho} height={tamanho} role="img" aria-label={rotulo} className="cli-avatar">
        <circle cx="60" cy="60" r="46" className="cli-avatar-iniciais-fundo" />
        <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="cli-avatar-iniciais">
          {iniciais(nome)}
        </text>
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 120 120" width={tamanho} height={tamanho} role="img" aria-label={rotulo} className="cli-avatar">
      <path d="M14 120 C14 92 36 82 60 82 C84 82 106 92 106 120 Z" fill={d.roupa} />
      <rect x="52" y="64" width="16" height="22" rx="6" fill={d.pele} />
      {d.longo && <path d="M33 54 C32 28 46 18 60 18 C76 18 89 28 88 54 L91 86 C80 93 40 93 29 86 Z" fill={d.cabelo} />}
      <ellipse cx="60" cy="50" rx="20" ry="23" fill={d.pele} />
      {d.curto && (
        <path d="M39 47 C38 29 48 23 60 23 C73 23 83 30 81 47 C76 37 68 34 60 34 C51 34 44 38 39 47 Z" fill={d.cabelo} />
      )}
      {d.longo && (
        <path d="M39 49 C38 29 50 25 60 25 C72 25 83 31 81 49 C74 39 66 35 58 35 C50 37 44 41 39 49 Z" fill={d.cabelo} />
      )}
      {d.barba && (
        <path d="M41 54 C42 71 50 77 60 77 C70 77 78 71 79 54 C74 64 68 66 60 66 C52 66 46 64 41 54 Z" fill={d.cabelo} />
      )}
      <circle cx="52" cy="51" r="1.9" fill={TRACOS_AVATAR.olhos} />
      <circle cx="68" cy="51" r="1.9" fill={TRACOS_AVATAR.olhos} />
      {d.oculos && (
        <g fill="none" stroke={TRACOS_AVATAR.olhos} strokeWidth="2.2">
          <circle cx="52" cy="51" r="6.5" />
          <circle cx="68" cy="51" r="6.5" />
          <path d="M58.5 51 h3" />
        </g>
      )}
      <path d="M54 62 Q60 66 66 62" fill="none" stroke={TRACOS_AVATAR.boca} strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
