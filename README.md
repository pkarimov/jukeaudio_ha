# Juke Audio for Home Assistant

> **Note:** This is a personal fork of [`pkarimov/jukeaudio_ha`](https://github.com/pkarimov/jukeaudio_ha) maintained for my own Home Assistant environment. While you are welcome to use it, issues and support requests are not actively monitored.

This is a custom Home Assistant integration for **Juke Audio** multi-zone amplifiers.

* HACS / Marketplace compliant custom repository

### What Changed in This Fork

* **Juke API v4 Compatibility:** Updated API handling to ensure full compatibility with Juke Audio API v4.
* **Ongoing Maintenance:** Actively maintained to keep pace with future Juke Audio firmware releases and Home Assistant Core updates.

---

## Installation

### Option 1: Install via HACS / Marketplace (Recommended)

1. Open **HACS** (or **Marketplace**) in Home Assistant and go to **Integrations**.
2. Click the **three-dots menu** in the top-right corner and select **Custom repositories**.
3. Enter `https://github.com/ChrisColotti/jukeaudio_ha` as the repository URL, select **Integration** as the category, and click **Add**.
4. Search for **Juke Audio**, click **Download**, and restart Home Assistant (**Settings** > **System** > **Restart**).

### Option 2: Manual Installation

1. Download or clone this repository.
2. Copy the `custom_components/jukeaudio_ha` folder into your Home Assistant `/config/custom_components/` directory.
3. Restart Home Assistant (**Settings** > **System** > **Restart**).

---

## Add and Configure the Integration

1. In Home Assistant, go to **Settings** > **Devices & Services**.
2. Click **+ Add Integration** in the bottom-right corner.
3. Search for **Juke Audio** and select it.
4. Enter your amplifier connection details:

![Configuration Dialog]<img width="601" height="673" alt="273409788-83496091-4b02-4bab-988f-0915619d216f" src="https://github.com/user-attachments/assets/327efc5c-113b-458b-8683-216e158f5399" />

### Configuration Parameters

* **Host:** IP address or hostname of your Juke amplifier (defaults to `juke.local`; using a static IP address is recommended if mDNS fails on your network).
* **Username:** Amplifier administrator username (`Admin` by default).
* **Password:** The password configured under **Administrator Settings** on your Juke amplifier.
* **Scan Interval:** How frequently (in seconds) Home Assistant polls the amplifier for status updates.

### Requirements

* Minimum Juke amplifier firmware version **4.2.1** (with API v4 support)

---

## Usage

This integration creates **Media Player** entities for each amplifier zone and input, along with **diagnostic sensors** for monitoring hardware and network status:

* **Zones:** Adjust volume, mute/unmute, and select which Juke audio source is mapped to each zone.
* **Inputs:** Switch between the different input types supported by your Juke amplifier.
