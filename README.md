# LoRa 868 MHz Telemetry & Spatial Range Analysis Suite

## Executive Summary

Wireless sensor networks and off-grid telemetry links frequently look great on paper, yet real-world RF performance degrades dramatically due to local terrain, foliage, urban structures, and indoor base-station placement. This project tests theoretical link budgets against actual field performance by combining an ESP32-S3 + RYLR896 868 MHz LoRa mobile roamer and indoor base station with an interactive Python geospatial analytics suite.

By pairing dual-log packet auditing (`lora_gps_log.csv` on the roamer vs. `base_received_log.csv` at the base station) with automated GPS quality filtering (satellite lock and HDOP thresholds), this tool strips away indoor multipath drift and stationary idle periods to reveal true packet delivery rates, RSSI/SNR signal heat maps, cumulative ground distance covered, and instantaneous range limits in suburban UK terrain (Bon-y-maen, Wales).

---

## Live Telemetry & Interactive Analysis Demos

### Base Node & Live Telemetry Ingestion
![Base Node Live Logging](basenode.gif)
*Figure 1: Indoor base station node (`ESP32-S3` + `RYLR896`) receiving real-time 868 MHz telemetry packets, logging payload coordinates, satellite lock counts, HDOP, RSSI, and SNR.*

### Walk Route & Terrain Overview

<img src="Analysis/Screenshot%202026-12-03%20142256.png" alt="Google Earth view of Bon-y-maen walk route" width="700" />

*Figure 2: Scaled Google Earth view showing the Bon-y-maen walk area and terrain around the base station and roamer loop.*

### Interactive Spatial & Playback Analyser

![Interactive Telemetry Analyser](Analysis/Recording2026-12-03165039-ezgif.com-optimize.gif)

*Figure 3: Interactive `tkinter` and `matplotlib` analysis suite demonstrating satellite/HDOP artefact filtering, packet range isolation, density-scaled markers, and variable-speed route playback.*

---

## Key Field Test Findings

- **Effective Suburban Range:** Achieved reliable link reception up to **577.8 m** around the Bon-y-maen lake loop with the base station positioned indoors near a window.
- **Signal Strength Profile:** Observed received signal strength ranging from **-34.0 dBm** at close proximity down to **-113.0 dBm** at the fringe of reception across open water and surrounding commercial infrastructure.
- **Packet Reliability:** Across the full session, **314 packets** were successfully decoded out of **423 sent** (**74.2% overall delivery rate**), boosted by ~30 minutes of close-range stationary operation near the base node prior to setting off. Once out on the walk itself, delivery dropped substantially to around **35%**, with packet loss clustering predictably behind elevation ridges and building obstructions.
- **Seasonal Canopy Impact:** Field testing conducted on 3 December 2026 benefited from winter conditions (deciduous trees devoid of leaves), minimising canopy attenuation compared with summer foliage.
- **GPS Artefact Mitigation:** Identified and isolated severe indoor GPS multipath drift (e.g., Packet `430` plotting in the middle of the lake with `-35 dBm` RSSI while the node was indoors) by enforcing minimum satellite lock (`Sats >= 5`) and HDOP filters.
- **Base Station Reference Coordinates:** Because the base station does not have its own GNSS/GPS module, its plotted reference location and range calculations are derived from the earliest logged roamer packet in `base_received_log.csv` (`df_base.iloc[0]`), taking advantage of starting the walk from the base station's vicinity.

---

## Hardware & LoRa Radio Configuration

### Node Architecture
| Component | Roamer (Mobile Node) | Base Station (Fixed Node) |
| :--- | :--- | :--- |
| **Microcontroller** | ESP32-S3 AMOLED 1.91 (SH8601) | ESP32 Dev Module |
| **LoRa Transceiver** | Reyax RYLR896 (868 MHz) | Reyax RYLR896 (868 MHz) |
| **Positioning** | GNSS/GPS Module (NMEA) | None fitted (derived from initial roamer fix) |
| **Data Logging** | Local CSV (`lora_gps_log.csv`) | Serial/CSV (`base_received_log.csv`) |[cite: 1, 6, 7]

### Pin Connections

#### Roamer Node (ESP32-S3 AMOLED 1.91)
* **Reyax RYLR896 LoRa (`UART2`):**
  * **ESP32-S3 `GPIO 13` (`LORA_RX`)** $\rightarrow$ RYLR896 `TX`
  * **ESP32-S3 `GPIO 14` (`LORA_TX`)** $\rightarrow$ RYLR896 `RX`
  * **Power & Ground:** Connect `VDD` and `GND` to the module's supported power and ground rails (verify board/module voltage requirements before powering)
* **GNSS / GPS Module (`UART1`):**
  * **ESP32-S3 `GPIO 16` (`GPS_RX`)** $\rightarrow$ GPS `TX`
  * **ESP32-S3 `GPIO 38` (`GPS_TX`)** $\rightarrow$ GPS `RX`
  * **Power & Ground:** Connect `VCC` and `GND` to the GNSS module's supported supply and ground rails
* **On-Board Peripherals (Defined in Firmware):**
  * **MicroSD (`SD_MMC` 1-bit):** `CLK` = `GPIO 9`, `CMD` = `GPIO 42`, `D0` = `GPIO 8`
  * **AMOLED Display (`SH8601` QSPI on `SPI2_HOST`):** `CS` = `GPIO 6`, `PCLK` = `GPIO 47`, `D0` = `GPIO 18`, `D1` = `GPIO 7`, `D2` = `GPIO 48`, `D3` = `GPIO 5`, `RST` = `GPIO 17`[cite: 7]

#### Base Station (ESP32 Dev Module)
* **Reyax RYLR896 LoRa (`UART2`):**
  * **ESP32 `GPIO 16` (`LORA_RX`)** $\rightarrow$ RYLR896 `TX`
  * **ESP32 `GPIO 17` (`LORA_TX`)** $\rightarrow$ RYLR896 `RX`
  * **Power & Ground:** Connect `VDD` and `GND` to the module's supported power and ground rails (verify board/module voltage requirements before powering)
* **GNSS / GPS Module:** Not fitted on the base station; reference coordinates are taken from the earliest logged roamer packet[cite: 2, 6].

### RYLR896 RF & Protocol Settings
- **Carrier Frequency:** `868 MHz` (UK/EU ISM Band)
- **Modulation:** LoRa Proprietary Chirp Spread Spectrum
- **Spreading Factor (SF):** `SF12` / `SF9` (configured via `AT+PARAMETER` for extended urban/suburban penetration)
- **Bandwidth (BW):** `125 kHz` (`7` in RYLR896 parameter indexing)
- **Coding Rate (CR):** `4/5` (`1`)
- **Programmed Preamble:** `12` symbols
- **Transmit Power:** `15 dBm` (max compliant ERP)
- **Payload Format:** `AUT_<LAT>_<LON>_Sats<COUNT>_HDOP<VAL>_N<PKT_ID>` (appended with `,<RSSI>,<SNR>` upon base reception)

---

## Interactive Analyser Features (`Analyse_lora_gui2.py`)

- **Packet ID Range Sliders:** Isolate specific segments of a field test (such as trimming out stationary pre-walk warm-up periods) with live recalculation of delivery percentages.
- **GNSS Quality Filtering:** Real-time sliders for **Minimum Satellites Locked** and **Maximum HDOP** to eliminate indoor multipath jumps and spurious coordinates.
- **Stationary Density Scaling:** Dynamically scales marker radii based on spatial transmission frequency so stationary dwell points stand out visually from moving segments.
- **Animated Route Playback:** Step-by-step walk replay with variable speed multipliers (`0.5x` to `10x Turbo`) and a **Lock Map Bounds** toggle to prevent viewport jitter.
- **Real-Time Distance Metrics:** Tracks both **cumulative walking distance** (step-by-step Haversine ground track) and **instantaneous Euclidean/great-circle distance** from the roamer's coordinates to the base reference point at every packet frame.

---

## Optimising Received Packets & Range: LoRa Tuning Strategies

To push past the current **577.8 m** boundary and improve packet reception reliability around obstructed terrain such as the Bon-y-maen lake loop, the following RF adjustments and procedural improvements can be applied to the RYLR896 modules:

- **Adjusting Spreading Factor (SF):**
  - *Current Setting:* `SF12` provides maximum receiver sensitivity, which helped maintain contact across the lake fringe (-113 dBm). However, it drastically increases time-on-air, making packets more susceptible to collisions if transmission intervals are short.
  - *Optimisation:* If testing under clearer line-of-sight conditions or shorter ranges, dropping to `SF9` or `SF10` can double data rates and reduce airtime congestion.
- **Tuning Bandwidth (BW):**
  - *Current Setting:* `125 kHz` standard ISM channel.
  - *Optimisation:* Narrowing the bandwidth down to `62.5 kHz` or `31.25 kHz` improves receiver sensitivity by lowering the noise floor, directly trading data speed for extended range.
- **Optimising Coding Rate (CR):**
  - *Current Setting:* `4/5` (minimum error correction overhead).
  - *Optimisation:* Shifting to `4/8` adds maximum error correction redundancy. While it slightly increases packet airtime, it significantly improves link survival in heavy multipath environments (such as areas bounded by commercial buildings and metallic industrial structures).
- **Base Station Antenna Placement:**
  - *Current Setup:* Indoors near a window.
  - *Optimisation:* Moving the base station antenna completely outdoors or mounting it higher on a mast clear of window frame attenuation can instantly yield a 5–10 dB improvement in RSSI, recovering packets lost behind building shadows.

---

## Quick Start

### 1. Prerequisites
Ensure Python 3.9+ is installed along with the required scientific and GUI packages:
```bash
pip install pandas numpy matplotlib
