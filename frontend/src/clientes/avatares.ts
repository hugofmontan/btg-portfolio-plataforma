/**
 * DEMO clientes: ilustrações dos clientes fictícios da aba Clientes (rascunho "opção A", 19/11).
 *
 * As cores daqui são DADO da ilustração (pele, cabelo, roupa, fundo), não da interface: por isso,
 * e só neste arquivo, ficam em hex (Ruling 11). O mapa é por id de cliente, no frontend, para não
 * depender da ficha (a T7 regenera as fichas); id sem entrada → o Avatar mostra as iniciais.
 */

export interface DescritorAvatar {
  /** fundo da faixa da foto no cartão */
  fundo: string;
  pele: string;
  cabelo: string;
  roupa: string;
  /** cabelo curto (franja sobre a testa) */
  curto: boolean;
  /** cabelo longo (atrás dos ombros e franja) */
  longo: boolean;
  barba: boolean;
  oculos: boolean;
}

/** Traços fixos de todas as ilustrações: olhos e armação dos óculos, boca. */
export const TRACOS_AVATAR = { olhos: "#233446", boca: "#8A4B2A" } as const;

export const AVATARES: Record<string, DescritorAvatar> = {
  "carlos-almeida": {
    fundo: "#DCE6F2",
    pele: "#E9B78E",
    cabelo: "#B9BEC6",
    roupa: "#4A5A6E",
    curto: true,
    longo: false,
    barba: true,
    oculos: true,
  },
  "marina-teles": {
    fundo: "#E3EEF0",
    pele: "#B97A4E",
    cabelo: "#3B2618",
    roupa: "#195AB4",
    curto: false,
    longo: true,
    barba: false,
    oculos: false,
  },
  "bruno-okada": {
    fundo: "#E6E7EA",
    pele: "#EEC9A3",
    cabelo: "#1F1B1A",
    roupa: "#0B2859",
    curto: true,
    longo: false,
    barba: false,
    oculos: false,
  },
  "patricia-lemos": {
    fundo: "#F1E9E2",
    pele: "#F2CBA6",
    cabelo: "#8A4B2A",
    roupa: "#323335",
    curto: false,
    longo: true,
    barba: false,
    oculos: false,
  },
  "rafael-moreira": {
    fundo: "#DDE9FA",
    pele: "#D6A178",
    cabelo: "#5A3A22",
    roupa: "#10408D",
    curto: true,
    longo: false,
    barba: true,
    oculos: false,
  },
};
