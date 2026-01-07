data_deleter is an interactive python script that lets you interactively select and delete points on a matplotlib plot, then save the resulting data to a csv file.

I created this script to help with initial quality control on raw meteorological data, to quickly remove erroneous points.


When run, this script will read in provided data file and display a scatter plot of the requested column, with the csv's index as the x-axis.

In the plot window, you can:
* Click to select a single point or to clear the selection.
* Click and drag to select points within a box
* Press 't' to ender "time selection" mode: click once to select the starting timepoint, and again to select the ending timepoint. All datapoint between the start and end timepoints will be selected.
* Press 'backspace' or 'delete' to set the y-values of all selected points to NaN
* Press 'r' to reset all changes.

Close the plot window to move on to the next requested column. 
When the final plot window is closed, the modified dataframe is saved to the specified output file, rewriting it if it exists.

Example usage: the following command will read `brooklyn_snotel.csv`, skipping the first 62 rows, parsing the value `-9999` as NaN, parsing the `Date` column into a datetime, and setting the `Date` column as the x-values for each plot. It will display 3 plots: first, one for SWE, one for Snow Depth, and one for Air Temperature. When the final plot is closed the file will be saved to `brooklyn_modified.csv`, writing all NaNs to the string `-9999` and writing the Date column in as the index.

Note that any quoted arguments will have to be bracketed by escape characters so that the shell doesn't strip them when it gets passed to python.

```bash
python data_deleter.py \
brooklyn_snotel.csv \
brooklyn_modified.csv \
--y_cols 'Snow Water Equivalent (in)' 'Snow Depth (in)' 'Air Temperature Observed (degF)' \
--pd_read_csv_kwargs skiprows=62 na_values=-9999 index_col='"Date"' parse_dates=['"Date"'] \
--pd_to_csv_kwargs index=True na_rep=-9999
```

For more info on command line usage, run `data_deleter.py -h`.