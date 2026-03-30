import ee
import folium
import os
import pandas as pd
import numpy as np
import math

# Initialize Earth Engine
# ee.Authenticate()
ee.Initialize(project='gis-hub-464402')

# ==========================================
# 1. PARAMETERS & DIRECTORY SETUP
# ==========================================
# Note: For the stress test, change this to a monsoon date like '2025-07-15'
TARGET_DATE = ee.Date('2025-07-15')
WINDOW_DAYS_S2 = 30
WINDOW_DAYS_L89 = 32 # Ensure 2 full Landsat 16-day cycles

RESULTS_DIR = "/home/Kdixter/Desktop/GIS_Simplified/tests/test_results_unified"
VISUALS_DIR = os.path.join(RESULTS_DIR, "test_visuals")
os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(VISUALS_DIR, exist_ok=True)

VIS_PARAMS_S2 = {'bands': ['B4', 'B3', 'B2'], 'min': 0, 'max': 3000, 'gamma': 1.4}
VIS_PARAMS_L89 = {'bands': ['SR_B4', 'SR_B3', 'SR_B2'], 'min': 0.0, 'max': 0.3, 'gamma': 1.4}

def add_ee_layer(self, ee_image_object, vis_params, name, show=False):
    try:
        map_id_dict = ee.Image(ee_image_object).getMapId(vis_params)
        folium.raster_layers.TileLayer(
            tiles=map_id_dict['tile_fetcher'].url_format,
            attr='Map Data &copy; Google Earth Engine',
            name=name,
            overlay=True,
            control=True,
            show=show
        ).add_to(self)
    except Exception as e:
        print(f"EE Layer failed to add: {e}")

folium.Map.add_ee_layer = add_ee_layer

def apply_white_background_s2(image, roi):
    return image.select(['B4', 'B3', 'B2']).unmask(3000).clip(roi)

def apply_white_background_l89(image, roi):
    # Unmasking with 1.0 (above the 0.3 max) renders as stark white
    return image.select(['SR_B4', 'SR_B3', 'SR_B2']).unmask(1.0).clip(roi)

def evaluate_spatial_completeness(image, roi, band_name):
    """Generic spatial completeness evaluator."""
    try:
        valid_dict = image.select(band_name).mask().reduceRegion(
            reducer=ee.Reducer.mean(), geometry=roi, scale=100, maxPixels=1e9
        ).getInfo()
        if valid_dict and band_name in valid_dict:
            return valid_dict[band_name]
        return 0
    except Exception as e:
        return 0

def get_medoid(collection):
    median = collection.median()
    def calc_dist(img):
        diff = img.subtract(median)
        dist = diff.pow(2).reduce(ee.Reducer.sum()).sqrt()
        return img.addBands(dist.multiply(-1).rename('negative_distance'))
    return collection.map(calc_dist).qualityMosaic('negative_distance').select(collection.first().bandNames())

# ==========================================
# 2. SENTINEL-2 TRACKS
# ==========================================
def get_s2_baseline(roi, date, days):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(roi).filterDate(start, end).median()

def get_s2_track_a(roi, date, days):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    def mask_qa60(image):
        qa = image.select('QA60')
        mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
        return image.updateMask(mask)
    return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(roi).filterDate(start, end).map(mask_qa60).median()

def get_s2_track_b(roi, date, days, threshold=60):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    s2_sr = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(roi).filterDate(start, end)
    s2_clouds = ee.ImageCollection('COPERNICUS/S2_CLOUD_PROBABILITY').filterBounds(roi).filterDate(start, end)
    joined = ee.ImageCollection(ee.Join.saveFirst('cloud_mask').apply(
        primary=s2_sr, secondary=s2_clouds, condition=ee.Filter.equals(leftField='system:index', rightField='system:index')
    ))
    return joined.map(lambda img: img.updateMask(ee.Image(img.get('cloud_mask')).select('probability').lt(threshold))).median()

def get_s2_track_c(roi, target_date, prob_threshold, max_days=90, step=15):
    for window in range(step, max_days + step, step):
        days_pre, days_post = window // 2, window - (window // 2)
        start, end = target_date.advance(-days_pre, 'day'), target_date.advance(days_post, 'day')
        
        s2_sr = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(roi).filterDate(start, end)
        s2_clouds = ee.ImageCollection('COPERNICUS/S2_CLOUD_PROBABILITY').filterBounds(roi).filterDate(start, end)
        try:
            joined = ee.ImageCollection(ee.Join.saveFirst('cloud_mask').apply(
                primary=s2_sr, secondary=s2_clouds, condition=ee.Filter.equals(leftField='system:index', rightField='system:index')
            ))
            masked_col = joined.map(lambda img: img.updateMask(ee.Image(img.get('cloud_mask')).select('probability').lt(prob_threshold)))
            if masked_col.size().getInfo() > 0:
                medoid = get_medoid(masked_col) 
                ratio = evaluate_spatial_completeness(medoid, roi, 'B4')
                if ratio >= 0.95: return medoid, ratio, window
        except Exception: continue
    return medoid, ratio, max_days

# ==========================================
# 3. LANDSAT 8/9 TRACKS
# ==========================================
def apply_l89_scale(image):
    optical = image.select('SR_B.').multiply(0.0000275).add(-0.2)
    return image.addBands(optical, overwrite=True)

def add_l89_probability(image):
    qa = image.select('QA_PIXEL')
    cloud_conf = qa.rightShift(8).bitwiseAnd(3)
    shadow_conf = qa.rightShift(10).bitwiseAnd(3)
    prob = cloud_conf.max(shadow_conf).multiply(33.33).rename('probability')
    return image.addBands(prob)

def get_combined_l89(roi, start, end):
    l8 = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2').filterBounds(roi).filterDate(start, end)
    l9 = ee.ImageCollection('LANDSAT/LC09/C02/T1_L2').filterBounds(roi).filterDate(start, end)
    return l8.merge(l9).map(apply_l89_scale).map(add_l89_probability)

def get_l89_baseline(roi, date, days):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    return get_combined_l89(roi, start, end).median()

def get_l89_track_a(roi, date, days):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    def mask_qa_pixel(image):
        qa = image.select('QA_PIXEL')
        mask = qa.bitwiseAnd(1 << 3).eq(0).And(qa.bitwiseAnd(1 << 4).eq(0))
        return image.updateMask(mask)
    return get_combined_l89(roi, start, end).map(mask_qa_pixel).median()

def get_l89_track_b(roi, date, days, threshold=60):
    start, end = date.advance(-days/2, 'day'), date.advance(days/2, 'day')
    return get_combined_l89(roi, start, end).map(lambda img: img.updateMask(img.select('probability').lt(threshold))).median()

def get_l89_track_c(roi, target_date, prob_threshold, max_days=120, step=16):
    for window in range(step, max_days + step, step):
        days_pre, days_post = window // 2, window - (window // 2)
        start, end = target_date.advance(-days_pre, 'day'), target_date.advance(days_post, 'day')
        col = get_combined_l89(roi, start, end)
        try:
            masked_col = col.map(lambda img: img.updateMask(img.select('probability').lt(prob_threshold)))
            if masked_col.size().getInfo() > 0:
                medoid = get_medoid(masked_col) 
                ratio = evaluate_spatial_completeness(medoid, roi, 'SR_B4')
                if ratio >= 0.95: return medoid, ratio, window
        except Exception: continue
    return medoid, ratio, max_days

# ==========================================
# 4. EXECUTE UNIFIED ANALYSIS
# ==========================================
print("Starting Unified S2 & Landsat Analysis...")
result_file_path = os.path.join(RESULTS_DIR, "unified_test_results.txt")

grids = {
    "1_Pasighat_Lower_Dibang": ee.Geometry.Point([95.32, 28.06]).buffer(5000).bounds(),
    "2_Tawang": ee.Geometry.Point([91.86, 27.58]).buffer(5000).bounds(),
    "3_Ziro": ee.Geometry.Point([93.82, 27.53]).buffer(5000).bounds()
}

thresholds_to_test = [20, 30, 40, 50, 60, 70, 80]

with open(result_file_path, "w") as rf:
    rf.write("=========================================================\n")
    rf.write(f"UNIFIED MULTI-SENSOR CLOUD PIPELINE TEST\nTARGET DATE: {TARGET_DATE.getInfo()['value']}\n")
    rf.write("=========================================================\n\n")

    for grid_name, roi in grids.items():
        rf.write(f"--- REGION: {grid_name} (10x10km Grid) ---\n")
        print(f"\nProcessing Grid: {grid_name}")
        
        # --- SENTINEL 2 EVALUATION ---
        print("  Evaluating Sentinel-2...")
        s2_base = get_s2_baseline(roi, TARGET_DATE, WINDOW_DAYS_S2)
        s2_ta = get_s2_track_a(roi, TARGET_DATE, WINDOW_DAYS_S2)
        s2_tb = get_s2_track_b(roi, TARGET_DATE, WINDOW_DAYS_S2, threshold=60)
        
        s2_base_r = evaluate_spatial_completeness(s2_base, roi, 'B4')
        s2_ta_r = evaluate_spatial_completeness(s2_ta, roi, 'B4')
        s2_tb_r = evaluate_spatial_completeness(s2_tb, roi, 'B4')
        
        rf.write(f"[SENTINEL-2]\n")
        rf.write(f" Baseline (No Mask, {WINDOW_DAYS_S2}d): {s2_base_r*100:.1f}%\n")
        rf.write(f" Track A (QA60, {WINDOW_DAYS_S2}d): {s2_ta_r*100:.1f}%\n")
        rf.write(f" Track B (<60% Prob, {WINDOW_DAYS_S2}d): {s2_tb_r*100:.1f}%\n")
        
        best_s2_win, best_s2_thresh, best_s2_ratio, best_s2_img = 90, 60, 0, None
        for thresh in thresholds_to_test:
            img, ratio, window = get_s2_track_c(roi, TARGET_DATE, thresh, 90, 15)
            # Make sure img is never completely lost
            if best_s2_img is None:
                best_s2_img = img
                
            if ratio >= 0.95 and window <= best_s2_win:
                if window < best_s2_win or thresh < best_s2_thresh:
                    best_s2_ratio, best_s2_thresh, best_s2_win, best_s2_img = ratio, thresh, window, img
            elif ratio > best_s2_ratio:
                # Record the absolute best valid ratio if 95% is never met
                best_s2_ratio, best_s2_thresh, best_s2_win, best_s2_img = ratio, thresh, window, img
                
        rf.write(f" -> Track C (Tuned): Threshold {best_s2_thresh}% at {best_s2_win} days ({best_s2_ratio*100:.1f}%)\n\n")

        # --- LANDSAT 8/9 EVALUATION ---
        print("  Evaluating Landsat 8/9...")
        l89_base = get_l89_baseline(roi, TARGET_DATE, WINDOW_DAYS_L89)
        l89_ta = get_l89_track_a(roi, TARGET_DATE, WINDOW_DAYS_L89)
        l89_tb = get_l89_track_b(roi, TARGET_DATE, WINDOW_DAYS_L89, threshold=60)
        
        l89_base_r = evaluate_spatial_completeness(l89_base, roi, 'SR_B4')
        l89_ta_r = evaluate_spatial_completeness(l89_ta, roi, 'SR_B4')
        l89_tb_r = evaluate_spatial_completeness(l89_tb, roi, 'SR_B4')
        
        rf.write(f"[LANDSAT 8/9]\n")
        rf.write(f" Baseline (No Mask, {WINDOW_DAYS_L89}d): {l89_base_r*100:.1f}%\n")
        rf.write(f" Track A (CFMASK, {WINDOW_DAYS_L89}d): {l89_ta_r*100:.1f}%\n")
        rf.write(f" Track B (<60% Prob, {WINDOW_DAYS_L89}d): {l89_tb_r*100:.1f}%\n")
        
        best_l89_win, best_l89_thresh, best_l89_ratio, best_l89_img = 120, 60, 0, None
        for thresh in thresholds_to_test:
            img, ratio, window = get_l89_track_c(roi, TARGET_DATE, thresh, 120, 16)
            # Make sure img is never completely lost
            if best_l89_img is None:
                best_l89_img = img
                
            if ratio >= 0.95 and window <= best_l89_win:
                if window < best_l89_win or thresh < best_l89_thresh:
                    best_l89_ratio, best_l89_thresh, best_l89_win, best_l89_img = ratio, thresh, window, img
            elif ratio > best_l89_ratio: 
                # Record the absolute best valid ratio if 95% is never met
                best_l89_ratio, best_l89_thresh, best_l89_win, best_l89_img = ratio, thresh, window, img
                
        rf.write(f" -> Track C (Tuned): Threshold {best_l89_thresh}% at {best_l89_win} days ({best_l89_ratio*100:.1f}%)\n\n")

        # --- MAP GENERATION ---
        print(f"  Generating unified folium map for {grid_name}...")
        centroid = roi.centroid(maxError=1).coordinates().getInfo()
        grid_map = folium.Map(location=[centroid[1], centroid[0]], zoom_start=12)
        
        # Add S2 Layers (Default Visible)
        grid_map.add_ee_layer(apply_white_background_s2(s2_base, roi), VIS_PARAMS_S2, 'S2: Baseline', show=False)
        grid_map.add_ee_layer(apply_white_background_s2(s2_ta, roi), VIS_PARAMS_S2, f'S2: Track A ({s2_ta_r*100:.1f}%)', show=False)
        grid_map.add_ee_layer(apply_white_background_s2(best_s2_img, roi), VIS_PARAMS_S2, f'S2: Track C Tuned ({best_s2_ratio*100:.1f}%)', show=True)

        # Add Landsat Layers (Default Hidden)
        grid_map.add_ee_layer(apply_white_background_l89(l89_base, roi), VIS_PARAMS_L89, 'L89: Baseline', show=False)
        grid_map.add_ee_layer(apply_white_background_l89(l89_ta, roi), VIS_PARAMS_L89, f'L89: Track A ({l89_ta_r*100:.1f}%)', show=False)
        grid_map.add_ee_layer(apply_white_background_l89(best_l89_img, roi), VIS_PARAMS_L89, f'L89: Track C Tuned ({best_l89_ratio*100:.1f}%)', show=False)
        
        folium.LayerControl().add_to(grid_map)
        grid_map.save(os.path.join(VISUALS_DIR, f"Unified_{grid_name}.html"))

print(f"Unified testing finished! Results saved to {RESULTS_DIR}")