# Void Squadron — Starfield & Background Generation Architecture

This document provides a comprehensive technical breakdown of the procedural starfield and celestial background generation systems in **Void Squadron**. It catalogues all background object classes, documents the mathematical and algorithmic methods used to generate continuous seamless parallax space, embeds visual schematics and architectural diagrams, and outlines recommended improvements and refactorings.

---

## 1. Architectural Overview & Design Principles

Void Squadron is built upon a **strictly decoupled 60 Hz simulation core** (`GameSimulation`) and an independent **Arcade 3.3.3 desktop rendering adapter** (`VoidSquadronWindow`). Background celestial generation is governed by `BackgroundDirector` in `src/void_squadron/generation/background.py` and supported by the procedural 3D globe rasterizer in `src/void_squadron/generation/planet_tex.py`.

### 1.1 Core Principles
1. **RNG Stream Independence:** Background generation operates on a dedicated `background` random stream derived from the run seed via `SeededStreams`. Visual variations, chunk lookups, and star distributions never consume from or alter the `encounters`, `drops`, or `audio` streams, guaranteeing bit-exact combat determinism and replay compatibility across visual changes.
2. **Chunk-Based Coordinate Virtualization:** Space is discretized into virtual vertical slices of height `CHUNK_HEIGHT = 360.0` logical pixels. Celestial props are placed relative to their chunk origin `(chunk_index * CHUNK_HEIGHT + prop.y)` rather than absolute coordinates.
3. **Continuous Multi-Speed Parallax:** Different celestial object types travel at distinct speeds relative to the player's downward camera glide (`0.14×` for deep nebulae/galaxies, `0.20×` for planetary systems, `0.25×–1.65×` for starfield layers, and `0.55×` for foreground asteroid clusters).
4. **Zero-Seam Window Queries:** Because layers travel at different rates, a single chunk coordinate cannot define the visible set across all layers. `BackgroundDirector.chunks_for_layer()` solves this by calculating the exact chunk interval visible for each layer's specific velocity and bounding margin.
5. **Strict Letterbox Containment:** All background rendering is bounded within an OpenGL scissor box (`self.ctx.scissor = (ox, oy, pw, ph)`), ensuring that planets, wide ring systems, and nebulae never bleed into the letterbox bars on ultra-wide or non-480×720 displays.

![Starfield Architecture Diagram](./assets/starfield/starfield_architecture.svg)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        VOID SQUADRON PARALLAX PIPELINE                                 │
├────────────────────────────────┬───────────────────────────────────────────────────────┤
│ Virtual Chunk Generator        │ Viewport Camera Query & Parallax Stacking             │
│                                │                                                       │
│ master_seed                    │ scroll_y += scroll_speed * dt                         │
│       │                        │                                                       │
│       ▼                        │ Layer 0: Nebulae & Galaxies (speed_mult = 0.14×)      │
│ derive_stream_seed("background")│   └─ chunks_for_layer(0.14, margin=±240 px)          │
│       │                        │                                                       │
│       ▼                        │ Layer 1: Planets & Moons (speed_mult = 0.20×)         │
│ chunk_rng(chunk_index)         │   └─ chunks_for_layer(0.20, margin=±280 px)          │
│       │                        │                                                       │
│       ▼                        │ Layers 2–4: Starfield Layers (0.25 + L * 0.35×)       │
│ BackgroundChunk:               │   └─ chunks_for_layer(sm, margin=±16 px)              │
│  • stars: (StarPoint, ...)     │                                                       │
│  • nebulae: (NebulaPatch, ...) │ Layer 5: Asteroid Clusters (speed_mult = 0.55×)       │
│  • props: (BackgroundProp, ...)│   └─ chunks_for_layer(0.55, margin=±115 px)          │
│                                │                                                       │
│ Caching & Eviction:            │ OpenGL Scissor Box:                                   │
│  • _cache[chunk_index]         │ self.ctx.scissor = (ox, oy, pw, ph)                   │
│  • Evict when k < min_chunk    │   └─ Zero bleed into desktop letterbox margins        │
└────────────────────────────────┴───────────────────────────────────────────────────────┘
```

---

## 2. Celestial Background Object Catalogue

The background generator creates **seven distinct categories of celestial features**, combining procedural vector geometry, multi-octave 3D spherical noise, and curated pixel-art sprites:

![Celestial Background Objects Catalogue](./assets/starfield/celestial_objects_overview.svg)

### 2.1 Multi-Layer Parallax Starfield (`StarPoint`)
The starfield forms the bedrock of spatial depth, composed of **3 to 5 independent depth planes** depending on the active biome (`biome.parallax_layers`).

- **Velocity Profile:** 
  $$\text{speed\_mult}(L) = 0.25 + L \times 0.35$$
  Layer 0 scrolls at `0.25×` (distant cosmic dust), Layer 1 at `0.60×`, Layer 2 at `0.95×`, Layer 3 at `1.30×`, and Layer 4 at `1.65×` (fast foreground stars).
- **Density:** $4 + L \times 2$ stars per chunk per layer (yielding 36 to 52 stars on-screen at any moment).
- **Physical Sizing & Luminance:**
  $$\text{size} = 0.75 + L \times 0.25 + \mathcal{U}(0.0, 0.35)\text{ px}$$
  $$\alpha = \min\left(0.62, 0.16 + L \times 0.09 + \mathcal{U}(0.0, 0.12)\right)$$
  Distant stars are sub-pixel pinpricks with gentle translucency; near stars are crisp 2.0–2.5 px beacons.
- **Coloration:** Stars are tinted with the current biome's `stars` palette hex code (e.g. Ice Blue `#dbeafe` in Cobalt Nebula; Warm Amber `#fef3c7` in Asteroid Belt; Soft Rose `#ffe4e6` in Crimson Ion Storm).

---

### 2.2 Deep-Space Nebulae (`NebulaPatch`, `kind="nebula"`)
Large interstellar dust and gas clouds occupying the deepest background plane (`speed_mult = 0.14×`). Nebulae glide smoothly across the screen, adding chromatic atmosphere without cluttering the combat lanes.

- **Spawn Rate:** 62% cosmic roll $\times$ 56% = ~34.7% per chunk.
- **Dimensions:** Width 170–310 px, Height 120–230 px, Tilt $\pm 55^\circ$.
- **Translucency:** Alpha between $0.24$ and $0.38$, ensuring high contrast against player and enemy bullets.
- **Morphological Variants:**
  1. `emission_cloud`: Expansive multi-lobed ionized gas complex with luminous core highlights.
  2. `planetary_ring`: Concentric glowing elliptical plasma rings surrounding a stellar remnant.
  3. `pillar_rift`: Vertical cosmic dust rift flanked by dense, glowing ionized ridges.
  4. `bipolar_jet`: Dual opposing plasma cones expanding outward from a central accretion node.
- **Color Harmonies:** Blends the primary biome nebula color with a contrasting secondary tone from `NEBULA_PALETTES` (Deep Violet `#5b21b6`, Cyan Teal `#0891b2`, Magenta Rose `#be185d`, Cosmic Cobalt `#2563eb`, Solar Amber Dust `#c2410c`, Emerald Ion `#059669`).

---

### 2.3 Deep-Space Galaxies (`NebulaPatch`, `kind="galaxy"`)
Fully rendered deep-sky galaxies featuring luminous stellar nuclei and sweeping starburst arms.

- **Spawn Rate:** 62% cosmic roll $\times$ 44% = ~27.3% per chunk.
- **Dimensions:** Width 115–215 px, Height 45–85% of width, Tilt $\pm 65^\circ$.
- **Translucency:** Alpha between $0.36$ and $0.54$.
- **Astronomical Morphologies:**
  1. `spiral_galaxy`: Classical two- or three-arm logarithmic spiral with bright central bulge and trailing starburst arms.
  2. `barred_spiral`: Elongated central stellar bar feeding trailing peripheral spiral arms.
  3. `elliptical_galaxy`: Smooth concentric ellipsoidal stellar halo with high core luminance.
  4. `ring_galaxy`: Hoag's Object-style ring of bright blue young star clusters detached from a golden nucleus.
- **Color Palettes (`GALAXY_PALETTES`):**
  - Blue-indigo spiral arms with warm golden core (`#38bdf8`, `#818cf8`, `#fef3c7`)
  - Violet-rose starburst with bright cream core (`#c084fc`, `#f472b6`, `#fffbeb`)
  - Cyan-sapphire spiral with amber core (`#60a5fa`, `#2dd4bf`, `#fde68a`)
  - Golden-crimson halo with brilliant white nucleus (`#fbbf24`, `#fb7185`, `#ffffff`)

---

### 2.4 Procedural 3D Terrestrial Planets (`planet_tex.py`)
To eliminate repetitive imported bitmap sheets, Void Squadron features **procedurally generated 3D terrestrial planets** rendered via orthographic spherical projection and 4-octave spherical fractional Brownian motion (fBm).

![Procedural 3D Terrestrial Planet Synthesis](./assets/starfield/planet_spherical_fbm.svg)

- **Sizing Standards:**
  - Minimum Scale: `0.50` $\rightarrow$ **48.0 px diameter** (exactly $1.0\times$ player ship width; at least $2\times$ the old legacy sprite).
  - Median Scale: `0.75` $\rightarrow$ **72.0 px diameter** (exactly $1.5\times$ player ship width).
  - Maximum Scale: `1.50` $\rightarrow$ **144.0 px diameter** (capped at $3.0\times$ player ship width).
- **Variants:**
  - `terrestrial`: Earth-analog featuring deep oceanic abysses, turquoise coastlines, lush lowlands, arid ochre subtropics, alpine peaks, polar ice caps, swirling cloud cover, and cyan Rayleigh atmospheric limb scattering.
  - `ocean_terra`: Archipelago water world with vast azure oceans, scattered tropical island chains, delicate white cloud swirls, and aquamarine atmosphere.
- **Shader Pipeline (`generate_terrestrial_planet_rgba`):**
  1. **Orthographic Normal Mapping:** For each pixel $(dx, dy)$ within radius $R$:
     $$nx = \frac{dx}{R}, \quad ny = \frac{dy}{R}, \quad nz = \sqrt{\max\left(0.0, 1.0 - nx^2 - ny^2\right)}$$
     This avoids UV map polar pinching and creates an authentic 3D sphere.
  2. **Spherical Coordinate Rotation:** The surface normal is rotated by planetary axial tilt and longitude seed:
     $$\mathbf{R} = \mathbf{R}_{\text{tilt}} \times \mathbf{R}_{\text{lon}} \times \begin{bmatrix} nx \\ ny \\ nz \end{bmatrix}$$
  3. **4-Octave Spherical fBm:** Elevation is calculated in 3D Cartesian coordinates:
     $$h(\mathbf{r}) = 0.56\,n_1(\mathbf{r}) + 0.27\,n_2(\mathbf{r}) + 0.12\,n_3(\mathbf{r}) + 0.05\,n_4(\mathbf{r})$$
  4. **Hypsometric Color Mapping:**
     - Abyssal Ocean: $h < -0.25$ (`deep_ocean` $\rightarrow$ `shallow_ocean`)
     - Coastline / Shore: $0.00 \le h < 0.055$ (`shore`)
     - Lowland / Forest: $0.055 \le h < 0.26$ (`lowland` $\rightarrow$ `highland`)
     - Mountain Peaks: $0.26 \le h < 0.44$ (`highland` $\rightarrow$ `peak`)
     - Polar Caps: $|ry| > 0.80 - 0.14\,h$ (`ice`)
  5. **Swirling Cloud Layer:** A high-frequency 3D noise layer thresholded at `cloud_bias` generates drifting, semi-transparent cloud formations.
  6. **Solar Shading & Rayleigh Limb:**
     - Sun direction vector $\mathbf{L} = (-0.58, 0.52, 0.627)$.
     - Halfway specular ocean highlight: $(\mathbf{N} \cdot \mathbf{H})^{22} \times 0.38$.
     - Atmospheric Fresnel rim: $(1.0 - nz)^{2.6} \times (0.28 + 0.52\,\text{lit})$.
     - Soft outer atmospheric glow halo extending 14% past the planetary radius.

---

### 2.5 Procedural Gas Giants & Extreme Worlds
Non-terrestrial planets are synthesized using Arcade 2D vector primitives with crepuscular shadow arcs:

- `ringed_gas`: Warm Saturn-analog gas giant with golden-amber atmospheric shear bands, back ring ellipse, planet body, and front ring rim.
- `ice_giant`: Neptune-analog with deep azure body, cyan atmospheric bands, and icy glow.
- `lava_world`: Volcanic proto-planet with dark basalt crust, glowing orange/rose magma rifts, and thermal haze.
- `desert_world`: Terracotta world with wind-carved dune ridges and shadowed impact craters.

---

### 2.6 Orbiting Moons (`MoonProp`)
Planets with scale $\ge 0.56$ ($> 54$ px diameter) have a 68% chance to spawn 1 or 2 orbiting moons.

![Orbiting Moons Depth Sorting](./assets/starfield/moon_orbit_depth.svg)

- **Scaled Diameter:**
  $$r_{\text{moon}} = \max\left(5.5, \min\left(20.0, r_{\text{planet}} \times \text{moon.scale}\right)\right)\text{ px}$$
  Yields moons between **11.0 px and 40.0 px diameter**, scaled strictly relative to their parent planet.
- **Orbital Distances:**
  - Inner Moon: $1.52\times$ to $2.05\times$ planet radius (clearing the atmosphere).
  - Outer Moon: $2.18\times$ to $2.85\times$ planet radius.
  - Ringed Gas Giants: Pushed outward to $\ge 1.95\times$ and $\ge 2.55\times$ to clear the outer ring rim.
- **Dynamic 3D Depth-Sorting:**
  The moon's vertical orbital plane position determines its Z-depth:
  $$\text{depth} = \sin(\text{orbit\_angle}) \times \sin(\text{orbital\_tilt})$$
  - **Back Orbit ($\text{depth} > 0$):** Drawn in **Pass 3a** *before* the planet globe so the planet naturally occludes the moon.
  - **Front Orbit ($\text{depth} \le 0$):** Drawn in **Pass 3c** *after* the planet globe with a 3D crescent shadow.
- **Mineral Palettes:** Icy silicate (`#cbd5e1`), dusty regolith (`#d6b98c`), slate cratered (`#94a3b8`), volcanic sulfur (`#fca5a5`), glacial ice (`#bae6fd`).

---

### 2.7 Multi-Rock Asteroid Clusters (`BackgroundProp`, `kind="asteroid"`)
Foreground asteroid encounters are rendered as coordinated multi-rock clusters derived from the CC0 base asteroid sprite.

![Asteroid Cluster Layout & Separation](./assets/starfield/asteroid_cluster_layout.svg)

- **Cluster Composition:** Groups of **2 to 4 individually scaled and rotated rocks**.
- **Bounded Dimensions:**
  - Base sprite visible rock width: $38.0$ px (inside the 96×96 canvas).
  - Minimum Scale: `0.52` $\rightarrow$ **~19.8 px visible rock diameter** (always readable).
  - Maximum Scale: `1.26` $\rightarrow$ **~47.9 px visible rock diameter** (strictly capped at the 48.0 px small planet size).
- **Spatial Separation:** To prevent awkward overlapping, cluster members are placed radially around a cluster centroid $(cx, cy)$ with relaxation collision checks:
  $$\text{dist}(p_1, p_2) \ge r_1 + r_2 + 10.0\text{ px}$$
  If overlapping, rocks are pushed outward along their radial bearing.
- **Dynamic Tumble:** Each rock receives an independent initial rotation angle ($0^\circ–360^\circ$) and a continuous tumble velocity ($\pm 6.0^\circ$ to $\pm 28.0^\circ/\text{s}$).

---

## 3. Detailed Generation & Query Method

### 3.1 Mathematical Formulation of Independent Layer Scrolling
When scrolling vertically at camera speed $V$ (default $72.0\text{ px/s}$):
$$\text{scroll\_y}(t) = \int_0^t V(\tau)\,d\tau$$

For any given parallax layer $k$ with speed multiplier $m_k$, the effective scroll displacement is:
$$Y_k = \text{scroll\_y} \times m_k$$

To find which chunks are currently intersecting the viewport $[0, H_{\text{logical}}]$ with bounding margin $[M_{\text{bottom}}, M_{\text{top}}]$:
$$\text{first\_chunk} = \left\lfloor \frac{Y_k - M_{\text{bottom}}}{H_{\text{chunk}}} \right\rfloor$$
$$\text{last\_chunk} = \left\lfloor \frac{Y_k + H_{\text{logical}} + M_{\text{top}}}{H_{\text{chunk}}} \right\rfloor$$

```python
def chunks_for_layer(
    self, speed_mult: float, margin_bottom: float = 0.0, margin_top: float = 0.0
) -> list[BackgroundChunk]:
    layer_scroll = self.scroll_y * speed_mult
    first = math.floor((layer_scroll - margin_bottom) / CHUNK_HEIGHT)
    last = math.floor((layer_scroll + LOGICAL_HEIGHT + margin_top) / CHUNK_HEIGHT)
    return [self.get_chunk(idx) for idx in range(first, last + 1)]
```

### 3.2 Coordinate Transform into Screen Space
For an object located at local chunk coordinate $(x, y)$ inside chunk $C$:
$$y_{\text{world}} = C \times H_{\text{chunk}} + y$$
$$y_{\text{logical}} = y_{\text{world}} - (\text{scroll\_y} \times m_k)$$
$$(s_x, s_y) = \left(ox + x_{\text{logical}} \times \text{scale}, \quad oy + y_{\text{logical}} \times \text{scale}\right)$$
where $(ox, oy)$ is the letterbox offset and $\text{scale}$ is the uniform aspect-ratio scale factor.

### 3.3 Render Pass Sequence
In `VoidSquadronWindow._draw_world()`, rendering is strictly ordered from furthest to nearest:

```
Pass 1: Nebulae & Galaxies (speed_mult = 0.14×)
  └─ Radial gradient clouds, tilted spiral disks, and starburst nuclei
Pass 2: Parallax Stars (speed_mult = 0.25× to 1.65×)
  └─ Layers 0 to 4 with alpha scaling and biome color tints
Pass 3a: Orbiting Moons - Behind Planet (depth > 0)
  └─ Drawn prior to parent planet globe
Pass 3b: Planetary Globes (speed_mult = 0.20×)
  └─ Procedural 3D terrestrial textures or vector gas/lava/desert bodies
Pass 3c: Orbiting Moons - In Front of Planet (depth <= 0)
  └─ Drawn with illuminated crescent and parent planet shadow
Pass 4: Spinning Asteroid Clusters (speed_mult = 0.55×)
  └─ 2–4 individually scaled, rotated, and tumbling rocks
```

### 3.4 Biome Theme Specifications (`biomes.json`)
Void Squadron cycles across **six distinct astronomical biomes**, each enforcing specific visual and physical parameters:

| Biome ID | Name | Void Color | Nebula Color | Stars Color | Layers | Asteroid Density | Starfield Feel |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `cobalt_nebula` | Cobalt Nebula | `#070f21` | `#16356b` | `#dbeafe` | 4 | 0.15 | Deep space serene blue |
| `asteroid_belt` | Asteroid Belt | `#14131a` | `#3d332c` | `#fef3c7` | 4 | 0.65 | Dense tumbling rock hazard |
| `orbital_graveyard` | Orbital Graveyard | `#0f151e` | `#2a3644` | `#cbd5e1` | 5 | 0.38 | Muted metallic wreck sky |
| `crimson_ion_storm` | Crimson Ion Storm | `#1b0b12` | `#5c192b` | `#ffe4e6` | 5 | 0.22 | Volatile ionized rose mist |
| `emerald_frontier` | Emerald Frontier | `#061714` | `#124237` | `#d1fae5` | 4 | 0.28 | Glowing aurora alien veil |
| `black_hole_outskirts` | Black-Hole Outskirts | `#080712` | `#2c1d4a` | `#ede9fe` | 5 | 0.45 | Event-horizon violet void |

---

## 4. Implemented Improvements & Architecture Upgrades

All architectural and visual refactorings proposed in this section have been **implemented and verified**:

### 4.1 Extracted Dedicated `BackgroundRenderer` Class (Decoupled `window.py`) — [Implemented]
- **Implementation:** Created `src/void_squadron/rendering/background_view.py` and package `src/void_squadron/rendering/__init__.py`. Extracted all celestial rendering methods (`_draw_nebula`, `_draw_moon`, `_draw_planet`, and the 4-pass background compositor) from `VoidSquadronWindow`.
- **Interface:** `VoidSquadronWindow` now maintains an instance of `BackgroundRenderer(self.ctx, self._textures)` and simply executes:
  ```python
  self.bg_renderer.draw(sim, scale, ox, oy, pw, ph, self._elapsed, self._to_screen)
  ```
- **Benefits:** Decouples Arcade visual rendering from game lifecycle logic, eliminates over 360 lines of procedural drawing from `app/window.py`, and allows visual routines to be tested independently.

### 4.2 High-Performance Starfield Rendering & Warp Streaks — [Implemented]
- **Implementation:** `BackgroundRenderer` supports dual-mode star drawing:
  - Sub-pixel circle points during standard cruising speeds ($72\text{ px/s}$).
  - Elongated vertical warp streaks when accelerating during hyperjump warp jumps:
    $$\text{streak\_len} = \min(52.0 \times \text{scale}, \text{current\_scroll\_speed} \times m_k \times 0.11 \times \text{scale})$$
    Drawn as crisp high-speed lines with width scaled to star size ($w = \max(1.0, \text{star.size} \times \text{scale} \times 0.85)$).
- **Benefits:** Yields a dramatic retro arcade hyperdrive jump with zero stutter or CPU overhead.

### 4.3 Real-Time Planetary Axial Spin & Dynamic Shading — [Implemented]
- **Implementation:** Integrated continuous axial rotation into `BackgroundRenderer`:
  $$\theta_{\text{axial}} = (\text{prop.rotation} + \text{elapsed} \times 1.5) \pmod{360^{\circ}}$$
  Applied across terrestrial globe textures, procedural vector planet features, and gas giant storm bands. Orbiting moons calculate exact orbital depths ($\sin(\text{moon\_angle})$) so moons orbit realistically in front of and behind the planetary sphere with dynamic crater shadows.
- **Benefits:** Brings previously static planets to life with smooth planetary rotation and deep orbital motion.

### 4.4 Horizontal Parallax Coupling with Player Ship Displacement — [Implemented]
- **Implementation:** Integrated horizontal camera parallax coupling into `BackgroundDirector` and `BackgroundRenderer`:
  $$x_{\text{render}} = x_{\text{prop}} - \text{player\_offset\_x} \times m_k \times 0.08$$
  Where `player_offset_x` smoothly tracks player displacement relative to center screen ($x_{\text{player}} - 240\text{ px}$) using exponential decay ($\Delta t \times 10.0$).
- **Layer Speeds ($m_k$):** Applied across all background passes:
  - Nebulae & Galaxies: $m = 0.14$
  - Multi-speed Stars: $m_k = 0.25 + k \times 0.35$ ($k \in [0, 4]$)
  - Planets & Moons: $m = 0.20$
  - Foreground Asteroid Clusters: $m = 0.55$
- **Benefits:** Responsive 3D depth perception when banking or dodging horizontally across the playfield.

### 4.5 Stage-Clear Hyperjump / Warp Star Streaking — [Implemented]
- **Implementation:** In `GameSimulation.step()`, during the 4.0-second `STAGE_CLEAR` phase, `warp_factor` is dynamically computed via a smooth sine acceleration curve:
  $$\text{warp\_factor} = 1.0 + \sin(\text{clear\_progress} \times \pi) \times 5.67$$
  This accelerates scroll speed from baseline $72\text{ px/s}$ to $480\text{ px/s}$ at the midpoint of the sector jump, triggering warp star streaking geometry.
- **Benefits:** Authentic arcade sector-transition ceremony with smooth acceleration and deceleration back to normal cruising speed.

### 4.6 Cosmic Hazard Interactivity & Micro-Debris Sparks — [Implemented]
- **Implementation:** Added `EventKind.ASTEROID_GLANCE` to `events.py`. During collision sweeps in `state.py`, player projectiles flying over foreground asteroids ($d \le r_{\text{rock}} + r_{\text{bullet}}$) emit glance events while preserving bullet life and damage. In `window.py`, `_drain_events()` handles `ASTEROID_GLANCE` to spawn deflection sparks (`COLOR_WHITE`, `COLOR_GOLD`, `(251, 146, 60)`).
- **Benefits:** World tactility and feedback without altering combat fairness or projectile consumption rules.

---

## 5. Verification & Testing

The starfield and background generator are verified by the automated test suite in `tests/unit/test_background_and_loader.py`:

1. **Deterministic Regeneration Test:** Confirms that chunks generated across 180 consecutive chunk indices maintain consistent object scaling and distribution.
2. **Planet Sizing Constraints:** Asserts that all planet diameters stay strictly within $[48.0, 144.0]\text{ px}$ with a median in $[60.0, 84.0]\text{ px}$.
3. **Moon Scaling & Orbit Constraints:** Asserts that moon diameters stay strictly within $[11.0, 40.0]\text{ px}$ and that 1 and 2 moon systems generate.
4. **Asteroid Scaling & Cluster Size:** Asserts that all clusters contain 2 to 4 rocks and that visible asteroid rock diameters stay within $[19.0, 48.0]\text{ px}$ (capped at small planet size).
5. **Procedural Terrestrial Texture Integrity:** Asserts that `generate_terrestrial_planet_rgba` outputs valid 96×96 RGBA buffers with transparent corners, soft limb halo alphas, and balanced ocean/land pixel distributions.
6. **Biome Transition Smoothing:** Asserts that biome transitions interpolate from $0.0$ to $1.0$ without frame drops, evicting stale chunks from `_cache`.
7. **Horizontal Parallax & Warp Acceleration:** Asserts that `BackgroundDirector.parallax_x_for_layer()` correctly applies depth-proportional displacement based on player offset, and that `update()` with `warp_factor` drives scroll speeds up to $480\text{ px/s}$.
8. **Cosmic Hazard Ricochet Test:** Asserts that player shots passing over foreground asteroids emit `EventKind.ASTEROID_GLANCE`, preserve projectile life without consumption, and prevent duplicate events.
9. **Decoupled BackgroundRenderer:** Asserts that `BackgroundRenderer` in `src/void_squadron/rendering/background_view.py` initializes, parses RGB hex values, and safely isolates rendering.
