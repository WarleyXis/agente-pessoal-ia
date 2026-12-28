const shapes = {
  panel: 'M12 3a9 9 0 1 0 9 9M12 8a4 4 0 1 0 4 4M17 3v4h4',
  routine: 'M6 3v6a3 3 0 0 0 3 3h6a3 3 0 0 1 3 3v6M3 6l3-3 3 3M15 18l3 3 3-3',
  device: 'M9 18h6M10 21h4M8.5 15a6 6 0 1 1 7 0c-.6.5-.8 1.2-.8 2H9.300c0-.8-.2-1.500-.8-2Z',
  link: 'M9 7V3M15 7V3M7 7h10v5a5 5 0 0 1-10 0ZM12 17v4',
  document: 'M6 3h8l4 4v14H6ZM14 3v4h4M9 12h6M9 16h6',
  note: 'M4 20h4L19 9l-4-4L4 16ZM13 7l4 4',
  project: 'M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16',
  mic: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0M12 18v3',
  play: 'M7 4l12 8-12 8Z',
  power: 'M12 3v9M7 6.500a8 8 0 1 0 10 0',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13',
  up: 'M6 14l6-6 6 6',
  down: 'M6 10l6 6 6-6',
  close: 'M6 6l12 12M18 6L6 18',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7v5l3 2',
  speech: 'M4 5h16v11H10l-4 4v-4H4Z',
  command: 'M4 6l6 6-6 6M12 18h8',
  app: 'M3 5h18v14H3ZM3 9h18',
  calendar: 'M4 6h16v14H4ZM4 10h16M8 3v4M16 3v4',
  branch: 'M7 8v8M7 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM17 10a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM17 10c0 4-5 3-9 6',
  browser: 'M3 5h18v14H3ZM3 9h18M6 7h.01M9 7h.01',
  folder: 'M3 6h6l2 2h10v11H3Z',
  add: 'M12 5v14M5 12h14',
  menu: 'M4 7h16M4 12h16M4 17h16',
};

export type IconName = keyof typeof shapes;

export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={shapes[name]} /></svg>;
}
