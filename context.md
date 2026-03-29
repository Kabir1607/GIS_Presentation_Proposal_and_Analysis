# Project Overview: Simplified LULC Classification Pipeline

This repository contains the refactored and simplified Land Use and Land Cover (LULC) classification system for Arunachal Pradesh in the Eastern Himalayas. The original, more complex implementation is preserved in the `Old_code_base/` folder.

The goal of this simplified codebase is to provide an end-to-end, modular pipeline that addresses the region's unique remote sensing challenges—namely chronic cloud cover, steep topographical shadows, and highly imbalanced LULC classes—while making it easier to run A/B tests, train models, and post-process results.

## 1. Target Land Cover Classes

The system is designed to classify 9 distinct land cover categories, which require specialized handling for imbalance (using K-Means SMOTE):
1. **Alpine Grassland** (Elevation constrained: 3000–4500m)
2. **Wet Paddy** (Lowland agriculture, ceiling 2500m)
3. **Jhum / Shifting Cultivation** (Mid-altitude slash-and-burn, ceiling 3500m)
4. **Urban**
5. **Water**
6. **Forest**
7. **Old-Growth Forest**
8. **Bamboo**
9. **Scrub**

## 2. Data Sources & Feature Engineering

The pipeline utilizes multi-sensor fusion and advanced embeddings:
* **Optical Sensors**: Sentinel-2 SR Harmonized (10-20m) and Landsat 8/9 SR (30m).
* **Spectral Indices**: 10 primary indices including NDVI, NDWI, SAVI, PRI, CAI, EVI, EVI2, HallCover, HallHeigth, and GCVI.
* **Topography & Climate**: ALOS AW3D30 DEM for slope/aspect and CHIRPS daily precipitation (annual mean).
* **Embeddings**: Google Satellite Embedding V1 (AEF V1 - 64-D vectors) and an experimental Gemini Embedding 2 integration (3072-D).

## 3. Core Pipeline Stages

To simplify the `Old_code_base`, the architecture is consolidated into these main functional stages:

### Stage A: Earth Engine Extraction & Preprocessing
* **Cloud Masking A/B Framework**: The data extractor tests four cloud strategies: C0 (Baseline Median), C1 (Landsat 8 QA_PIXEL), C2 (Sentinel-2 s2cloudless <50%), and C3 (Cloud Score Plus >= 0.6).
* **Topographic Correction**: Sun-Canopy-Sensor (SCS+C) correction is applied to compensate for terrain illumination differences. 
* **Noise Reduction**: Optional unsupervised preprocessing using DBSCAN (to remove outliers) and K-Means/LDA for feature augmentation.

### Stage B: Spatial Validation (Preventing Data Leakage)
Geospatial data leakage is prevented via a rigorous framework:
* **Moran's I**: Calculates spatial autocorrelation to find distance thresholds of independence.
* **kNNDM**: Generates cross-validation folds matching real-world distance distributions.
* **Adversarial Validation (DAV)**: Ensures train and test splits are appropriately out-of-distribution to guarantee model robustness.

### Stage C: Ensemble Modeling & A/B Tracks
The model architecture utilizes a synergistic neural ensemble optimized via Bayesian search. 
* **Base Learners**: XGBoost (tabular baseline), 1D-CNN (spectral neighborhood patterns), and LSTM (sequential band dependencies).
* **Meta-Learners**: Logistic Regression and MLP stackers.

To support both current mappings and backward compatibility, the project evaluates models on two parallel tracks:
* **Track A (Modern Performance)**: Uses all available data (S2 + L8 + Gemini AEF + Indices).
* **Track B (Historical Continuity)**: Restricted strictly to shared Landsat optical bands to allow backcasting to the 1990s (Landsat 5/7).

### Stage D: Rule-Based Post-Processing
Raw predictions are spatially and temporally refined using hard logic:
* **Elevation/Slope Envelopes**: E.g., Alpine Grassland restricted to 3000–4500m; Jhum on flat ground (<5°) reclassified as Wet Paddy.
* **Temporal Logic**: E.g., Urban cannot revert to Forest; Water cannot jump to Jhum in a single year.
* **Proximity Corrections**: Water with High Height Above Nearest Drainage (HAND > 10m) is reclassified as Forest to fix shadow misclassifications.

## 4. Evaluation Metrics
Models are primarily evaluated using a **Custom Macro F1 Score** (excluding classes with <30 samples) to handle imbalanced categories, alongside mIoU, overall accuracy, and adversarial validation ROC AUC.