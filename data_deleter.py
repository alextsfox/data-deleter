import time, argparse, textwrap
import matplotlib.pyplot as plt
import pandas as pd

from interactiveplot import run_interactive_plot

def main():
    parser = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=textwrap.dedent(
    '''
    Interactive matplotlib cursor for selecting and modifying data points.

        When run, this script will display a plot of the data from the specified CSV file.
        * To select a single point, click once
        * To select points within a bounding box, click and (slowly) drag to select points.
        * Press "t" to enter time-wise selection mode: click once to set the start of the time range, then click again to set the end of the time range.
        * Press 'backspace' or 'delete' to set the y-values of the selected points to NaN.
        * Press 'r' to reset all modifications.
        * Click somewhere else in the plot to clear the current selection, or to start a new selection.
        * If you selected multiple y-columns, closing the plot window to move on to the next column.
        * If no more columns remain after closing the plot window, the a copy of the original file will be saved to the output path, with any deleted points set to NaN.
        
        Example usage: the following command will read 'data.csv' by skipping rows [0,2,3], parse -9999 as NaN, parse the TIMESTAMP column into a datetime, and set it as the index.
        It will then plot the 'temperature' and 'humidity' columns for modification, against the TIMESTAMP index.
        Finally, it will save the modified data to 'modified_data.csv', writing -9999 for NaNs and including the index (TIMESTAMP) in the output file.
            
            python mpl_cursor_test.py \\
            data.csv \\
            modified_data.csv \\
            --y_cols temperature humidity \\
            --pd_read_csv_args skiprows=[0,2,3] na_values=["-9999"] index_col="TIMESTAMP" parse_dates=["TIMESTAMP"] \\
            --pd_to_csv_args index=True na_rep="-9999"
    '''
    ))

    parser.add_argument('data_file', type=str, help='Path to the input data file (CSV format).')
    parser.add_argument('output_file', type=str, help='Path to the output data file (CSV format).')
    parser.add_argument('--y_cols', nargs='*', default=None, help='Names of y columns to modify. If not provided, all columns except index will be used.')
    parser.add_argument('--pd_read_csv_args', nargs='*', default=[], help='Additional arguments for pandas read_csv as key=value pairs.')
    parser.add_argument('--pd_to_csv_args', nargs='*', default=[], help='Additional arguments for pandas to_csv as key=value pairs.')
    
    args = parser.parse_args()

    data = pd.read_csv(args.data_file, **{k: eval(v) for k, v in (arg.split('=') for arg in args.pd_read_csv_args)})
    y_cols = args.y_cols if args.y_cols is not None else [col for col in data.columns if col != data.index.name]

    for y_col in y_cols:
        x = data.index.values
        y = data[y_col].values.astype(float)

        fig, ax = plt.subplots()
        ax.set_xlabel(data.index.name if data.index.name is not None else 'Index')
        ax.set_ylabel(y_col)

        data[y_col] = run_interactive_plot(fig, ax, x, y)

        plt.close(fig)

    data.to_csv(args.output_file, **{k: eval(v) for k, v in (arg.split('=') for arg in args.pd_to_csv_args)})

if __name__ == '__main__':
    main()




        


