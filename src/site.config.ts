// Site-wide settings. Change the museum's name here and it updates everywhere.
export const site = {
  name: 'Blueprint Museum',
  tagline: 'Interactive 3D models of great structures and machines',
  description:
    'A growing digital museum of bridges, aircraft, spacecraft and other landmarks of engineering, built in Blender and explorable in your browser. See inside every model.',
  github: 'https://github.com/blueplanet-ai/blueprint-museum',
  linkedin: 'https://www.linkedin.com/in/chuheel',
};

// Chuhee's other sites, linked in the footer of every page.
export const sisterSites = [
  { name: 'Little Blue Atlas', href: 'https://blueplanet-ai.github.io/little-blue-atlas/' },
  { name: 'Time and Attention on the Move', href: 'https://blueplanet-ai.github.io/' },
];

// Filters on the home page, in this order. A model's `category` must be one of these keys.
export const categories = {
  landmarks: 'Landmarks',
  aircraft: 'Aircraft',
  spacecraft: 'Spacecraft',
  vehicles: 'Vehicles',
  robots: 'Robots',
  scifi: 'Sci-fi',
} as const;

export type Category = keyof typeof categories;
