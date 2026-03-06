#!/bin/bash

# Set directories
INPUT_DIR="output"
OUTPUT_DIR="parquet"

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

# Check if input directory exists
if [ ! -d "$INPUT_DIR" ]; then
    echo "Error: $INPUT_DIR directory not found"
    exit 1
fi

# Iterate through all GeoJSON files
for geojson_file in "$INPUT_DIR"/*.geojson; do
    # Skip if no files found
    [ -e "$geojson_file" ] || continue
    
    # Get filename without extension
    filename=$(basename "$geojson_file" .geojson)
    
    # Convert using geopandas (or gdal ogr2ogr if installed)
    tmp_file="$OUTPUT_DIR/$filename.tmp.parquet"
    output_file="$OUTPUT_DIR/$filename.parquet"
    
    gpio convert "$geojson_file" "$output_file"
    
    echo "Adding bounding box to $output_file..."

    gpio add bbox "$output_file" "$tmp_file" --force
    rm "$output_file"

    echo "Performing Hilbert curve sorting on $output_file..."
    gpio sort hilbert "$tmp_file" "$output_file"
    rm "$tmp_file"

    
    if [ $? -eq 0 ]; then
        echo "✓ Successfully converted: $filename"
    else
        echo "✗ Failed to convert: $filename"
    fi
done

echo "Conversion complete!"