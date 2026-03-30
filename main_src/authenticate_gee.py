import ee

if __name__ == '__main__':
    print("Starting Earth Engine Initialization...")
    
    try:
        # Step 1: Try to initialize using existing saved credentials
        ee.Initialize(project='gis-hub-464402')
        print("Earth Engine initialized successfully using existing credentials!")
        
    except ee.EEException:
        # Step 2: If credentials aren't found (or are expired), authenticate
        print("Credentials not found or expired. Starting authentication process...")
        ee.Authenticate()
        ee.Initialize(project='gis-hub-464402')
        print("Authentication and initialization successful!")
        
    except Exception as e:
        # Catch any other unexpected errors (like network issues)
        print(f"An unexpected error occurred: {e}")

    # You can now proceed with your extraction logic
    print("Ready to run the extraction script.")