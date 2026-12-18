// World registry: scenario data selects a world by id; worlds are reusable
// across missions of the same industry.
import { buildConstruction } from "./construction";
import { buildFactory } from "./factory";
import { buildPetrochem } from "./petrochem";
import type { WorldBuild, WorldBuilder, WorldContext } from "./types";

const WORLDS: Record<string, WorldBuilder> = {
  petrochem: buildPetrochem,
  construction: buildConstruction,
  factory: buildFactory,
};

export class UnknownWorldError extends Error {}

export function hasWorld(id: string): boolean {
  return id in WORLDS;
}

export function buildWorld(id: string, ctx: WorldContext): WorldBuild {
  const builder = WORLDS[id];
  if (!builder) throw new UnknownWorldError(`World "${id}" is not available`);
  return builder(ctx);
}
