# Minecraft 3D Model Voxeliser

Turn a GLB, glTF, OBJ or STL model into a Minecraft Java build. Inspect five
preview angles, tune the block colours and export a Sponge v3 `.schem` with
a materials list. Use the desktop app for interactive editing or the command
line for repeatable conversions.

[Try the lighthouse example](#from-obj-to-minecraft-java) or [install from source](#install-from-source).

![Minecraft Voxeliser desktop interface with model controls and preview](docs/voxeliser.png)

## Help and feedback

[![Report a bug](docs/feedback/bug.svg)](https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template=bug.yml)
[![Request a feature](docs/feedback/feature.svg)](https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template=feature.yml)
[![Report a conversion issue](docs/feedback/conversion.svg)](https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template=conversion.yml)
[![Get help](docs/feedback/help.svg)](https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template=help.yml)

[Search existing issues](https://github.com/DoozyP/MinecraftVoxeliser/issues) or
choose **Help & feedback** in the desktop app to open one of these forms.
GitHub requires sign-in to submit. Reports are public, so remove personal paths
and sensitive information from screenshots and logs.

## Install from source

You need **Python 3.12 or newer** with pip. Clone this repository or download
and extract its ZIP. Run the setup commands from the folder containing
`pyproject.toml`.

```sh
git clone https://github.com/DoozyP/MinecraftVoxeliser.git
cd MinecraftVoxeliser
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
mcvoxel-gui
```

If you installed a newer Python, substitute its version for `-3.12`. If
PowerShell blocks activation, run `.\.venv\Scripts\python.exe -m pip install -e .`
and `.\.venv\Scripts\mcvoxel-gui.exe` directly. Use
`.\.venv\Scripts\mcvoxel.exe` for CLI commands in that case.

### macOS or Linux

```sh
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
mcvoxel-gui
```

In a new terminal, repeat the activation step before running `mcvoxel-gui`
or `mcvoxel`. Keep the checkout in place because the install is editable.

**Optional Draco support.** If a GLB requires `KHR_draco_mesh_compression`,
install Node.js 22 or newer with npm and run `npm ci` in the repository root.
The app detects the local glTF Transform decoder automatically. You can also
re-export the model as an uncompressed GLB.

## From OBJ to Minecraft Java

![Red and white lighthouse on a rocky headland overlooking a wooded cove in Minecraft Java](docs/lighthouse-minecraft.jpg)

*The [lighthouse schematic](examples/lighthouse/lighthouse.schem) in Minecraft Java 26.2,
placed with WorldEdit 7.4.5 on a stony shore. This screenshot uses Complementary
Reimagined 5.8.1 shaders. You can import the build without shaders.*

<details>
<summary>Compare the Voxeliser preview</summary>

![Isometric voxel preview of a red and white harbour lighthouse](docs/lighthouse.png)

</details>

The **harbour lighthouse** is a solid decorative build, 21 blocks wide,
49 high and 21 deep. Its 7,727 blocks are red, white, grey and yellow
concrete. The yellow lantern is decorative and does not emit light.

**Try it in Minecraft.** Download [lighthouse.schem](examples/lighthouse/lighthouse.schem)
using GitHub's **Download raw file** button. Copy it to the
[WorldEdit schematics folder](#place-the-build-with-worldedit). In an open
area of a test world with WorldEdit installed, run these commands one at a time.

```text
//schem load lighthouse.schem
//paste -a
```

Air is skipped, but the lighthouse can replace existing blocks. Use `//undo`
immediately if needed.

**Recreate it from the OBJ.** Keep [lighthouse.obj](examples/lighthouse/lighthouse.obj)
and [lighthouse.mtl](examples/lighthouse/lighthouse.mtl) together. The MTL file
supplies the colours. After installation, open the OBJ in the desktop app,
set **Height** to 48, choose **Solid (filled)** and **concrete**, then select
**Generate preview and schematic**. Or run this from the repository root.

```sh
mcvoxel convert examples/lighthouse/lighthouse.obj --height 48 --palette concrete --output output/lighthouse
```

The importer may report separate components and open edges where the colour
bands meet. For this model, keep Solid mode and compare the isometric preview
with the image above. The boundary adds one block to the target height.
Import `output/lighthouse/lighthouse.schem` using the same commands above.

## Make your first schematic

1. Launch `mcvoxel-gui` and drag [examples/cube.obj](examples/cube.obj) onto
   the window. You can also browse for a file or drop a folder and select a
   model from its contents.
2. Check the output directory. Use a separate folder for each build because
   another conversion can overwrite earlier previews and material lists.
3. Under **Geometry**, set the target height to 16 and choose **Solid**.
   Under **Block palette**, choose `concrete`. The cube has no texture, so
   seeing a single block type is expected.
4. Select **Generate preview and schematic**. Check the preview tabs and
   **Materials**. If something looks wrong, open **Conversion log** for
   warnings. The time estimate improves with repeated conversions.
5. Select **Open output folder** to find `cube.schem`. Generation already
   saved the file.

### Command-line equivalent

```sh
mcvoxel convert examples/cube.obj --height 16 --palette concrete --output output/cube
mcvoxel convert --help
```

The CLI writes these files to `output/cube/`.

| File | Use |
| --- | --- |
| `cube.schem` | Import into a compatible schematic editor. The filename comes from the input model. |
| `preview_{front,back,left,right,iso}.png` | Inspect the build from five angles. Pass `--no-preview` to skip rendering. |
| `materials.csv` and `materials.json` | Check how many of each block the build needs. |
| `creative_materials.mcfunction` | Get one sample of each block type with `give` commands. |
| `metadata.json` | Check actual dimensions, settings and warnings. |

The target height sets the scale. A voxel on each boundary can make the
result one block taller. Check `metadata.json` before planning a tight fit.
Review paths in metadata before sharing. The local timing history
`.mcvoxel-timings.json` lives in the parent of the output directory.

### Place the build with WorldEdit

Use a WorldEdit installation that supports Sponge v3 and a test world
where you have permission to paste. Back up valuable worlds first.

1. Copy `cube.schem` into `config/worldedit/schematics/` or, on
   Bukkit/Spigot/Paper, `plugins/WorldEdit/schematics/`. Create the
   `schematics` folder if needed.
2. In an open area, run `//schem load cube.schem` and then `//paste -a`.
   This skips air blocks but can replace existing blocks.
3. Use `//undo` immediately if the placement is wrong.

See the [WorldEdit clipboard guide](https://worldedit.enginehub.org/en/latest/usage/clipboard/)
for custom paths and paste options. The exporter defaults to Java data
version `3953` (1.21). Set `--data-version` to change that tag. Choose
blocks available in your target game version as changing the tag does
not convert newer blocks.

## Convert your own model

Replace the paths below with your own files. Quote paths containing spaces.

| Input | Preparation |
| --- | --- |
| GLB or glTF | Keep external buffers and textures at their referenced relative paths. Only rigged models support posing. |
| OBJ | Keep the referenced MTL files and texture images with the model. |
| ASCII or binary STL | Export STEP or native CAD solids to STL first. STL supplies geometry only and defaults to grey. |

For a sideways CAD export, rotate the model before scaling and assign a
single block using the source material name `STL`.

```sh
mcvoxel convert input/model.stl --rotate-x 90 --height 40 --force-block-for-material STL=minecraft:purple_concrete --output output/model-stl
```

### Geometry and colour

- Set a target height of 1–256 blocks. Start small, especially for wide
  models. Heights above 128 can use substantial memory. Use `--rotate-x`,
  `--rotate-y` or `--rotate-z` in degrees to align the model with Y up.
- Use **Solid** for watertight models, **Shell** for thin surfaces or
  intentional openings, and **Repair then fill** to try fixing normals and
  small holes. Check warnings for disconnected parts and missing detail.
- Adjust **Alpha cutoff** (default 16 out of 255) to reveal opaque surfaces
  behind transparent pixels. Set **Block type limit** to simplify gathering
  materials, or leave it unlimited for closer colour matching.

```sh
mcvoxel convert input/model.glb --height 60 --voxel-mode shell --alpha-threshold 24 --max-block-types 16 --output output/shell
```

### Palettes and block rules

Start with `pokemon` (default), `latest-no-gravity`, `concrete`, `wool`
or `terracotta`. The broader `latest-no-gravity` set targets Minecraft Java
26.2 and skips falling blocks and partial shapes. Select **Edit…** to filter
blocks, change swatch colours and save a custom JSON palette. Use **Load…**
or `--palette my_palette.json` to reuse it.

Select an exported block to exclude or replace it, then generate again.
**Force material** assigns a specific block to a source material. Quote
the entire rule if the material name contains spaces.

```sh
mcvoxel convert input/model.glb --height 40 --exclude-block minecraft:prismarine --output output/filtered
mcvoxel convert input/model.glb --height 40 --exclude-block-for-material "Material #37=minecraft:black_wool" --output output/eyes
mcvoxel convert input/model.glb --height 40 --force-block-for-material "Material #37=minecraft:cyan_concrete" --output output/cyan
```

For textured previews, select a local Minecraft client JAR or resource-pack
ZIP under **Preview textures** or pass `--resource-pack path/to/client.jar`.
The app also looks for installed packs and falls back to sampled colours
when textures are unavailable.

### Pose a rigged GLB or glTF

Select a bone under **Pose** and adjust its X/Y/Z rotation. Uncheck a bone
to hide the geometry it controls and its descendants. **Show all** restores
visibility. You can reset rotations, mirror paired bones and save the pose
and visibility as JSON for another copy of the same rig.

In **Live pose**, left-drag to rotate the camera, right-drag to pan, scroll
to zoom and double-click to reset. This view shows the source mesh. Generate
again to apply the pose to the schematic.

```sh
mcvoxel convert input/model.glb --height 40 --pose poses/wave.json --hide-bone "049 LShoulder" --output output/wave
```

Use the exact bone names from your model. Repeat `--hide-bone` for more parts.

## Development

```sh
python -m pip install -e ".[test]"
python -m pytest
```

Optional pose integration tests use external rigged models. For Draco-compressed
fixtures, install Node.js 22 or newer and run `npm ci` before testing. Set
`MCVOXEL_RIG_MODELS` to the directory containing the expected `5.glb`,
`8.glb`, `9.glb` and `16.glb` fixtures to run them.

The converter combines scene instances, centres the mesh on X/Z, aligns its
base to Y=0 and scales it uniformly. It voxelises the geometry, samples
surface colours using UVs and matches them to blocks in Lab colour space.
The exporter writes gzip-compressed Sponge v3 NBT with block data in
`x + z * width + y * width * length` order.

See [scripts](scripts/) for the palette generators and
[src/mcvoxel/data](src/mcvoxel/data/) for bundled palettes.

## Example credits

[**Tangela**](https://sketchfab.com/3d-models/tangela-e0ba16a9cae94102bdb92507fbc452e2)
by [nguyenlouis32](https://sketchfab.com/nguyenlouis32) is credited in
`examples/scene.gltf` under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Example assets have separate terms from the code. Check the relevant
permissions before redistributing a model or its converted build.

## License

The [MIT License](LICENSE) covers the code. Third-party example assets retain their own terms.
