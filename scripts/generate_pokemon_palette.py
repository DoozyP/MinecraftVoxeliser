from __future__ import annotations

import argparse
import json
from pathlib import Path


EXACT_BLOCKS = {
    "amethyst_block", "andesite", "basalt", "blackstone", "bone_block",
    "bricks", "calcite", "clay", "coal_block", "cobbled_deepslate",
    "cobblestone", "crimson_nylium", "crying_obsidian", "dark_prismarine",
    "deepslate", "deepslate_bricks", "deepslate_tiles", "diamond_block",
    "diorite", "dirt", "dripstone_block", "emerald_block", "end_stone",
    "end_stone_bricks", "glowstone", "gold_block", "granite", "honeycomb_block",
    "iron_block", "lapis_block", "magma_block", "moss_block", "mossy_cobblestone",
    "mossy_stone_bricks", "mud", "mud_bricks", "nether_bricks", "nether_wart_block",
    "netherite_block", "netherrack", "obsidian", "ochre_froglight", "packed_mud",
    "pale_moss_block", "pearlescent_froglight", "polished_andesite",
    "polished_basalt", "polished_blackstone", "polished_blackstone_bricks",
    "polished_cinnabar", "polished_deepslate", "polished_diorite",
    "polished_granite", "polished_sulfur", "polished_tuff", "prismarine",
    "prismarine_bricks", "purpur_block", "quartz_block", "quartz_bricks",
    "raw_copper_block", "raw_gold_block", "raw_iron_block", "red_nether_bricks",
    "red_sandstone", "redstone_block", "resin_block", "resin_bricks",
    "sandstone", "sculk", "sea_lantern", "shroomlight", "smooth_basalt",
    "smooth_quartz", "smooth_red_sandstone", "smooth_sandstone", "smooth_stone",
    "soul_sand", "soul_soil", "stone", "stone_bricks", "sulfur", "sulfur_bricks",
    "terracotta", "tuff", "tuff_bricks", "verdant_froglight", "warped_nylium",
    "warped_wart_block",
    "waxed_copper_block", "waxed_exposed_copper", "waxed_weathered_copper",
    "waxed_oxidized_copper",
}


def included(name: str) -> bool:
    return (
        name in EXACT_BLOCKS
        or name.endswith(("_concrete", "_wool", "_terracotta", "_planks"))
        and not name.endswith("_glazed_terracotta")
        or name.startswith("stripped_") and name.endswith(("_log", "_stem", "_block"))
    )


def generate(source: Path, output: Path) -> int:
    entries = json.loads(source.read_text(encoding="utf-8"))
    selected = [entry for entry in entries if included(entry["block"].split(":", 1)[1])]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(selected, indent=2) + "\n", encoding="utf-8")
    return len(selected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Wrote {generate(args.source, args.output)} blocks to {args.output}")


if __name__ == "__main__":
    main()
