# Minecraft 3D Model Voxeliser

`minecraft-voxelizer` turns a textured `.glb`, `.gltf`, or `.obj` triangle
model into a coloured Minecraft build. It normalises and voxelises geometry,
samples surface textures through mesh UV coordinates, perceptually matches
those colours to clean full Minecraft blocks, and writes a Sponge Schematic v3.

Geometry cleanup, Litematica output, and Baritone automation remain outside
the current phase.

## Requirements and installation

- Python 3.12 or newer
- Models should be watertight for reliable solid filling
- OBJ material files and referenced textures should be kept beside the OBJ

```console
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[test]"
npm install
```

On macOS or Linux, activate with `source .venv/bin/activate` instead.

`npm install` provides the local glTF Transform decoder used automatically for
GLB files requiring `KHR_draco_mesh_compression`, including optimized assets
from the Pokémon 3D API repository. Ordinary GLB, glTF, and OBJ files do not
need a transcoding pass.

## Usage

```console
mcvoxel convert input/pikachu.glb --height 45 --output output/pikachu
```

## Desktop application

Launch the visual interface with:

```console
mcvoxel-gui
```

Or run the executable directly from the project environment:

```console
.venv\Scripts\mcvoxel-gui.exe
```

Drop a `.glb`, `.gltf`, `.obj`, or an entire model folder anywhere on the
window. Folder drops are scanned recursively; if several models are present,
the app asks which one to open. It validates external glTF buffers and textures
and OBJ material dependencies before enabling conversion.

The desktop interface provides target height, X/Y/Z rotations, palettes,
global and material-specific block exclusions, block replacements, live
conversion logging, five preview angles, material counts, and output-folder
access. Selecting an exported material enables quick exclusion or replacement
before regenerating the model.

Conversions use a determinate progress bar and display a live ETA. Each stage
reports its elapsed time, and texture sampling reports processed surface voxels
and overall completion. Timing history for the last five matching runs is kept
locally in `output/.mcvoxel-timings.json`, so repeated conversions of the same
model, height, palette, geometry mode, and preview setting become more accurate.
The first run uses measured progress and is marked as calculating until enough
work has completed to estimate the remainder.

Rigged GLB/glTF models also show a **Pose** panel. Select a bone in the tree,
adjust its X/Y/Z rotation, and the **Live pose** tab refreshes automatically
after a short pause. This fast shaded-mesh preview does not voxelise or export
the model, so it can be used while posing. Generate the normal Minecraft
preview when the pose is ready. Poses can be
saved as JSON, loaded onto another copy of the same rig, reset per bone or in
full, and mirrored from a left bone to its right-side partner. The generated
schematic uses the posed geometry. OBJ and unrigged models continue to work,
but do not expose movable bones.

Uncheck a bone in the hierarchy to hide geometry primarily weighted to that
bone and all of its descendants. The Live pose preview updates immediately,
and hidden parts are omitted from the generated schematic. **Show all** restores
the complete model. Visibility is saved in pose JSON, and the equivalent CLI
option is repeatable: `--hide-bone "049 LShoulder"`.

The Live pose camera is interactive: left-drag uses an arcball so the clicked
point acts like a grab point and rotation begins from the current model pose,
use the mouse wheel to zoom, right-drag to pan, and double-click to restore the
default isometric view. Camera movement reuses the cached posed mesh and does
not reload the model.

Use **Force material** when a small source material (for example an iris) must
always use one Minecraft block. Enter rules such as
`Material #37=minecraft:cyan_concrete`. Unlike repeated exclusions, this cannot
fall through to another unwanted dark or textured block.

Click **Edit…** beside the palette selector to create a reusable custom
palette visually. Search or filter blocks by category, check only the blocks
you want the matcher to use, double-click a colour swatch to calibrate it, or
add/remove blocks. Saved JSON palettes are stored wherever you choose (the
default is `config/palettes`) and are selected automatically after saving.

This creates:

```text
output/pikachu/
  pikachu.schem
  materials.json
  materials.csv
  creative_materials.mcfunction
  metadata.json
  preview_front.png
  preview_back.png
  preview_left.png
  preview_right.png
  preview_iso.png
```

The default Minecraft Java data version is `3953` (Minecraft 1.21). Override
it when targeting a different game version:

```console
mcvoxel convert model.obj --height 60 --output output/model --data-version 3953
```

## Model reliability controls

The converter preserves each material's own texture and UV mapping, filters
texture samples smoothly, and respects RGBA transparency. Transparent pixels
fall through to the nearest opaque surface, preventing eye, hair, foliage, and
decal cards from becoming dark rectangular blocks. **Alpha cutoff** controls
the transparency threshold (default `16`).

Choose a geometry mode when a model has gaps, thin parts, or open surfaces:

- **Solid** fills the model and is best for ordinary character builds.
- **Shell** keeps only the voxelised surface and avoids joining intentional gaps.
- **Repair then fill** fixes normals and small holes before producing a solid.

The conversion log warns about transparent materials, non-watertight meshes,
disconnected components, details smaller than one block, and source materials
that disappear. **Block type limit** can reduce the number of materials needed
for a build; leave it at Unlimited when colour accuracy matters most.

```console
mcvoxel convert model.glb --height 60 --voxel-mode shell --alpha-threshold 24 --max-block-types 16 --output output/model
```

Minecraft previews can use real block textures from a Minecraft client JAR or
resource-pack ZIP. Select one with **Preview textures → Browse…**, or pass
`--resource-pack path/to/client.jar`. The app automatically discovers locally
installed JARs and resource packs when possible. It resolves blockstates and
model texture references, including mod namespaces. If an asset is unavailable,
the preview uses the voxel's sampled source colour instead of a pink square.

The Live pose renderer also samples each model triangle's actual texture rather
than flattening a whole material to one average colour. This preserves markings
such as Pidgey's light tan feathers and dark brown borders while posing.

The default `pokemon` palette is an editable curated set of 165 stable,
full-cube blocks. It combines concrete, wool, terracotta, planks, stripped
woods, polished stone, masonry, minerals, quartz, prismarine, Nether shades,
froglights, moss, mud, resin, cinnabar, sulfur, and waxed copper. It avoids
noisy workstations, ores, glazed patterns, foliage decay, melting blocks, and
dangerous blocks. Its source is `config/palettes/pokemon.json`.

Restrict matching or provide custom JSON:

```console
mcvoxel convert model.obj --height 60 --output output/model --palette concrete
mcvoxel convert model.obj --height 60 --output output/model --palette my_palette.json
```

The built-in `latest-no-gravity` palette is generated from the official
Minecraft Java 26.2 client assets. It contains 371 textured, full-cube building
blocks and excludes every gravity-affected family, including sand, red sand,
gravel, suspicious sand/gravel, all concrete powders, anvils, and dragon eggs.
It also excludes partial shapes such as slabs, stairs, walls, and fences so the
schematic dimensions remain reliable:

```console
mcvoxel convert model.glb --height 60 --palette latest-no-gravity --output output/model
```

The reproducible generators are `scripts/generate_minecraft_palette.py` and
`scripts/generate_pokemon_palette.py`; pass the former an official client JAR
whenever a newer Minecraft release becomes available, then regenerate Pokémon
from the updated everything palette.

Rotate a model before it is centred, scaled, and voxelised. X/Z rotations can
exchange the source vertical axis with Minecraft's Y axis:

```console
mcvoxel convert model.glb --height 40 --output output/model --rotate-x 90
mcvoxel convert model.glb --height 40 --output output/model --rotate-z -90
```

Apply a saved skeletal pose from the command line:

```console
mcvoxel convert model.glb --height 40 --pose poses/wave.json --output output/model-wave
```

A pose file contains rotation degrees keyed by the model's bone names:

```json
{
  "name": "Wave",
  "bones": {
    "LArm": [0, 0, 35],
    "LForeArm": [0, 0, 55]
  }
}
```

The pose loader supports standard dense, zero-initialised, and sparse glTF
accessors, multiple skins, and vertices without bone weights. This includes
the differently structured rigs used by Pokémon API models 5, 8, and 9.

Remove an undesirable match while keeping the rest of a rich palette:

```console
mcvoxel convert model.glb --height 40 --output output/model --exclude-block minecraft:prismarine
```

For multi-material models, exclude a block only from a named source material:

```console
mcvoxel convert model.gltf --height 40 --output output/model \
  --exclude-block-for-material Material_63=minecraft:prismarine
```

Heights above 128 can consume substantial memory. The MVP rejects heights
above 256. Input orientation is preserved; rotate the source in a 3D editor if
its Y axis is not vertical.

## Pipeline

The implementation keeps each stage independent:

```text
model import -> normalisation -> voxelisation -> UV colour sampling -> Lab palette matching -> export
```

All scene mesh instances are transformed into scene coordinates and combined.
The lowest point is moved to Y=0, the model is centred on X/Z, and a single
uniform scale is applied. Voxel coordinates are then translated into positive
schematic coordinates.

## Schematic format notes

The exporter targets Sponge Schematic v3. Its root contains a `Schematic`
compound; block palette and varint data are nested under `Blocks`; block data
uses `x + z * width + y * width * length` order; and the final NBT is gzip
compressed. Output gzip timestamps are fixed so identical inputs and settings
produce identical bytes.

The Minecraft `DataVersion` is game-version-specific and therefore exposed as
a CLI setting instead of being embedded throughout the exporter.

## Tests

```console
pytest
```

Tests cover uniform scaling, ground alignment, coordinate bounds, approximate
cube dimensions, schematic structure and dimensions, material/block counts,
colour conversion, texture sampling, and deterministic output.
