export type Step =
  | { type: 'device'; entity_id: string; name: string; on: boolean }
  | { type: 'wait'; seconds: number }
  | { type: 'say'; text: string }
  | { type: 'app'; name: string }
  | { type: 'command'; text: string };

export interface RoutineDraft {
  name: string;
  enabled: boolean;
  phrases: string[];
  on_open: boolean;
  at: string | null;
  days: number[];
  start: string | null;
  end: string | null;
  steps: Step[];
}

export interface Routine extends RoutineDraft {
  id: string;
  last_run: string | null;
}

export interface Device {
  id: string;
  name: string;
  kind: string;
  state: string;
}

export interface Home {
  connected: boolean;
  url: string;
  devices: Device[];
  error: string;
}

export const everyDay = [0, 1, 2, 3, 4, 5, 6];
export const dayNames = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];
export const appNames = ['bloco de notas', 'calculadora', 'paint'];

export const emptyRoutine: RoutineDraft = {
  name: '', enabled: true, phrases: [], on_open: false, at: null, days: everyDay, start: null, end: null, steps: [],
};

export const templates: RoutineDraft[] = [
  { ...emptyRoutine, name: 'Chegada em casa', phrases: ['cheguei', 'tô em casa', 'voltei'],
    steps: [{ type: 'say', text: 'Bem-vindo de volta, senhor.' }] },
  { ...emptyRoutine, name: 'Saindo de casa', phrases: ['tô saindo', 'vou sair'],
    steps: [{ type: 'say', text: 'Até logo, senhor. Cuido de tudo por aqui.' }] },
  { ...emptyRoutine, name: 'Boa noite', phrases: ['boa noite', 'vou dormir'],
    steps: [{ type: 'say', text: 'Boa noite, senhor. Descanse bem.' }] },
  { ...emptyRoutine, name: 'Bom dia', phrases: ['bom dia'],
    steps: [{ type: 'say', text: 'Bom dia, senhor.' }, { type: 'command', text: 'Diga a data e a hora de agora em uma frase.' }] },
];

export function describeStep(step: Step) {
  switch (step.type) {
    case 'device': return `${step.on ? 'Ligar' : 'Desligar'} ${step.name}`;
    case 'wait': return `Esperar ${step.seconds} s`;
    case 'say': return `Falar “${step.text}”`;
    case 'app': return `Abrir ${step.name}`;
    case 'command': return `Pedir “${step.text}”`;
  }
}

export function describeSchedule(routine: RoutineDraft) {
  const parts = [];
  if (routine.on_open) parts.push('Ao abrir o Atlas');
  if (routine.at) parts.push(`Às ${routine.at}`);
  if (routine.start && routine.end) parts.push(`Das ${routine.start} às ${routine.end}`);
  if (routine.days.length < 7) parts.push(routine.days.map((day) => dayNames[day]).join(', '));
  return parts;
}
