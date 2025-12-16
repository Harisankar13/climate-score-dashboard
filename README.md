# Climate Score Dashboard  
**Predicting future SBTi adoption using machine learning**

---

## Overview

This project analyses the climate ambition of large U.S. companies and answers a forward-looking question:

> **Which companies are likely to adopt Science Based Targets (SBTi) next?**

Using publicly available data (SBTi and financial indicators), the project:
- Trains a machine-learning model to learn the characteristics of current SBTi adopters
- Estimates adoption probabilities for non-adopting companies
- Presents results through an interactive web dashboard

The focus is **prediction and explanation**, not just descriptive reporting.

---

## Key questions answered

1. Which companies are most likely to adopt SBTi targets next?
2. How confident is the model in these predictions?
3. What financial and sectoral characteristics distinguish adopters from non-adopters?
4. Which sectors show the largest gap between current and expected adoption?

---

## Data sources

- **Science Based Targets initiative (SBTi)**  
  Company-level data on approved and committed climate targets

- **Yahoo Finance (via `yfinance`)**  
  Market capitalisation, revenue, sector, and industry data

> The project also supports a **synthetic demo dataset** (5,000 companies) to showcase model behaviour and visualisations at scale.

---

## Machine learning approach

- **Model**: Random Forest Classifier  
- **Target variable**: Whether a company has an SBTi target (binary)
- **Features**:
  - Market capitalisation
  - Revenue
  - Capital expenditure (CapEx)
  - CapEx intensity
  - Sector (categorical)

### Model evaluation
- Performance is evaluated using **ROC AUC (Area Under the ROC Curve)**
- Typical AUC values:
  - ~0.70 for the real Fortune-100-scale dataset
  - ~0.65–0.70 for the synthetic demo dataset

---

## Dashboard structure

### 1. Likely next SBTi adopters
A ranked table of **non-adopting companies** with the highest predicted probability of future adoption.

### 2. Probability distribution
Comparison of predicted adoption probabilities for:
- Companies that already have SBTi targets
- Companies that do not

### 3. Feature comparison panels
Distribution comparisons (median and interquartile range) for:
- Revenue
- Market capitalisation
- CapEx intensity  
Across adopters, expected adopters, and other non-adopters.

### 4. Sector expectation gap
Sector-level comparison between:
- Actual SBTi adoption rates
- Expected adoption rates based on model predictions

---

## Project structure

### data/
- `raw/` — original input files (downloaded datasets)
- `processed/` — cleaned datasets used by the dashboard  
  - `final_dataset.csv` (real)
  - `final_dataset_synth.csv` (demo)

### scripts/
- `build_dashboard_json.py` — trains the model and generates `dashboard_data.json`

### web_kpi/
- `index.html` — dashboard UI layout
- `app.js` — D3 visualisation logic
- `vendor/` — third-party libraries  
  - `d3.min.js`
- `web_shared/` — generated outputs consumed by the UI  
  - `dashboard_data.json`

### project root
- `docker-compose.yml` — Docker Compose setup
- `Dockerfile` — Docker image build instructions
- `requirements.txt` — Python dependencies
- `README.md` — documentation
