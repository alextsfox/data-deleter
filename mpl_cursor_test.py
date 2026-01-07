import time
import numpy as np
import matplotlib.pyplot as plt
import argparse
import pandas as pd

# How to use:
# - Click (press and release within 100ms) on a point to select it.
# - Click and drag to draw a rectangle to select multiple points. (drag slooowly)
# - Time-wise selection mode: press 't' to enable, then click to select start and end timepoints.
# - Press 'delete' or 'backspace' to set selected points' y-values to NaN.
# - Press 'r' to reset all points to their original values.
# - Close the plot window to save modified y values to 'modified_data_y.txt'.

# TODO
# 1. let the user run this on a data frame with multiple y-columns. The script is re-run for each y-column, saving the the modified y-values to a new file at the very end
# e.g. python mpl_cursor_test.py data.csv --pd_read_csv_args 'index_col=0' 'skiprows=3' --y_cols col1 col2 col3 --out modified_data.csv
# 3. does this work with multiple subplots? ie. can I select points in one subplot only? Easy workaround: if we want to modify multiple subplots, just run multiple instances of the script, one for each y-column.
# 4. add a "all-plot time-wise" selection mode (press y to enable), selects all points in the time range across all subplots.
# 5. consider implementing this as a class


CLICK_THRESHOLD = 0.05  # threshold (seconds) to distinguish click vs drag
PICKER_RADIUS = 5       # "fudge factor" radius (pixels) to detect clicks
MARKER_SIZE = 5      # size of scatter plot markers
DEFAULT_COLOR = np.array([0.121, 0.466, 0.705, 1.0])
SELECTION_COLOR = np.array([1.0, 0.4, 0.0, 1.0])
EXTRA_MARKER_KWARGS = {}  # extra kwargs to pass to scatter plot markers, e.g. alpha or edgecolor.

def ar1(n, phi=0.9, seed=None):
    """Generate an AR(1) time series of length n with lag-1 autocorrelation parameter phi."""
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    err = rng.normal(size=n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + np.sqrt(1 - phi**2)*err[i]
    return x

def load_data():
    """Load x/y from disk, falling back to the example arrays when files are missing."""
    try:
        x_vals = np.loadtxt('data_x.txt')
        y_vals = np.loadtxt('data_y.txt')
    except OSError:
        x_vals = np.arange(18000)
        y_vals = ar1(18000, phi=0.995, seed=42) * 10 + 50
        # introduce some outliers
        y_vals[1000] += 50
        y_vals[5000] -= 40
        y_vals[1800] += 70
    return x_vals, y_vals.astype(float)


def modify_plot(fig, ax, x, y):
    # start with no points selected or modified
    modified_y = y.copy()
    selected_mask = np.zeros_like(x, dtype=bool)

    # plot the data
    # offsets is an (N, 2) array of x/y pairs
    scatter = ax.scatter(x, modified_y, s=MARKER_SIZE, picker=PICKER_RADIUS, **EXTRA_MARKER_KWARGS)
    offsets = scatter.get_offsets()

    # set up colors for plotting
    # default color is blue if none set
    facecolors = scatter.get_facecolors()
    if facecolors.size == 0:
        base_rgba = DEFAULT_COLOR
        colors = np.tile(base_rgba, (len(x), 1))
        scatter.set_facecolors(colors)
    else:
        base_rgba = facecolors[0].copy()
        if len(facecolors) != len(x):
            colors = np.tile(base_rgba, (len(x), 1))
            scatter.set_facecolors(colors)
        else:
            colors = facecolors

    # colors for special states
    # nans are light gray, selected points are orange
    nan_color = np.array([0.8, 0.8, 0.8, 0.3])
    selected_color = SELECTION_COLOR

    # rectangle used for drag-to-select box selections
    selection_box = plt.Rectangle(
        (0, 0), 0, 0, 
        fill=False, edgecolor='0.4', linestyle='--', linewidth=1.2, visible=False
    )
    ax.add_patch(selection_box)
    drag_state = {'start': None, 'press_time': None, 'box_active': False}

    # helpers for time-wise selection mode
    time_lines = (
        ax.axvline(0, color='crimson', linestyle='--', linewidth=1.2, visible=False),
        ax.axvline(0, color='orange', linestyle='--', linewidth=1.2, visible=False),
    )
    mode_text = fig.text(0.02, 0.95, '', color='crimson', fontsize=10,
                        ha='left', va='top', transform=fig.transFigure)
    time_select = {'active': False, 'start': None, 'lines': time_lines}

    def update_plot(needs_draw=True):
        """Update offsets/colors in-place and redraw if requested.
        
        needs_draw: whether to trigger a redraw of the figure
        """
        
        offsets[:, 1] = modified_y

        # update colors based on nan/selected status
        scatter.set_offsets(offsets)
        colors[:] = base_rgba
        nan_mask = np.isnan(modified_y)
        colors[nan_mask] = nan_color

        # points that are selected and not nans
        if selected_mask.any():
            highlight_mask = selected_mask & ~nan_mask
            colors[highlight_mask] = selected_color
        scatter.set_facecolors(colors)
        if needs_draw:
            fig.canvas.draw_idle()

    def cancel_time_mode(hide_lines=False):
        """Disable time-wise mode and optionally hide guide lines."""
        time_select['active'] = False
        time_select['start'] = None
        mode_text.set_text('')
        if hide_lines:
            for line in time_select['lines']:
                line.set_visible(False)
        fig.canvas.draw_idle()

    def handle_time_click(event):
        """Process clicks while in time-wise selection mode."""
        if not time_select['active']:
            return False
        if event.inaxes != ax or event.button not in {1, None} or event.xdata is None:
            return True
        # first click sets the start marker
        if time_select['start'] is None:
            time_select['start'] = event.xdata
            start_line = time_select['lines'][0]
            start_line.set_xdata([event.xdata, event.xdata])
            start_line.set_visible(True)
            mode_text.set_text('Time selection: click end time')
            fig.canvas.draw_idle()
            return True

        # second click finalizes the window
        start_val = time_select['start']
        end_val = event.xdata
        xmin, xmax = sorted((start_val, end_val))
        start_line, end_line = time_select['lines']
        start_line.set_xdata([xmin, xmin])
        start_line.set_visible(True)
        end_line.set_xdata([xmax, xmax])
        end_line.set_visible(True)
        mode_text.set_text('')
        time_select['active'] = False
        time_select['start'] = None
        fig.canvas.draw_idle()

        mask = (x >= xmin) & (x <= xmax) & (~np.isnan(modified_y))
        if not np.array_equal(selected_mask, mask):
            selected_mask[:] = mask
            update_plot()
        return True

    def select_single_point(event):
        """Pick the closest point reported by the scatter's built-in picker."""
        contains, info = scatter.contains(event)
        if not contains:
            return
        
        # in the case that multiple overlapping points are returned, choose the first non-nan value
        for idx in info.get('ind', []):
            if np.isnan(modified_y[idx]):
                continue
            if selected_mask[idx]:
                return  # nothing changed
            selected_mask[:] = False
            selected_mask[idx] = True
            if selection_box.get_visible():
                selection_box.set_visible(False)
            update_plot()
            return

    def on_key(event):
        """Handle key press events for deleting or resetting points."""

        if event.key == 't':
            if time_select['active']:
                cancel_time_mode(hide_lines=True)
            else:
                time_select['active'] = True
                time_select['start'] = None
                for line in time_select['lines']:
                    line.set_visible(False)
                mode_text.set_text('Time selection: click start time')
                fig.canvas.draw_idle()
            return

        if event.key in {'delete', 'backspace'}:
            if not selected_mask.any():
                return
            modified_y[selected_mask] = np.nan
            selected_mask[:] = False
        elif event.key == 'r':
            modified_y[:] = y
            selected_mask[:] = False
        else:
            return

        cancel_time_mode(hide_lines=True)
        if selection_box.get_visible():
            selection_box.set_visible(False)

        update_plot()

    def on_press(event):
        """Start timing a click/drag inside the axes."""

        # ignore clicks outside the axes or with no data coords
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return

        if handle_time_click(event):
            return
        
        # start of box
        drag_state['start'] = (event.xdata, event.ydata)

        # time the press for distinguishing click vs drag
        drag_state['press_time'] = time.perf_counter()

        drag_state['box_active'] = False
        
        selection_box.set_visible(False)

    def on_motion(event):
        """Update the drag rectangle while moving the mouse (post-threshold)."""

        # ignore motions if no drag in progress or outside axes/returned no data coords
        if drag_state['start'] is None or event.inaxes != ax:
            return
        if event.xdata is None or event.ydata is None:
            return
        
        elapsed = 0.0
        if drag_state['press_time'] is not None:
            elapsed = time.perf_counter() - drag_state['press_time']
        
        # do nothing unless the click threshold has been exceeded
        if elapsed < CLICK_THRESHOLD:
            return
        
        # if we get here we are in box-drag mode
        drag_state['box_active'] = True

    def on_release(event):
        """Dispatch to single-point or box selection based on press duration."""

        # ignore releases if no drag in progress or outside axes
        if drag_state['start'] is None:
            return
        
        # reset drag state
        elapsed = 0.0
        if drag_state['press_time'] is not None:
            elapsed = time.perf_counter() - drag_state['press_time']
        x0, y0 = drag_state['start']
        x1 = event.xdata if event.xdata is not None else x0
        y1 = event.ydata if event.ydata is not None else y0
        box_active = drag_state['box_active']
        drag_state['start'] = None
        drag_state['press_time'] = None
        drag_state['box_active'] = False

        # if the elapsed time is below threshold, do single-point selection
        if elapsed < CLICK_THRESHOLD or not box_active:
            selection_box.set_visible(False)
            select_single_point(event)
            return

        xmin, xmax = sorted((x0, x1))
        ymin, ymax = sorted((y0, y1))
        selection_box.set_xy((xmin, ymin))
        selection_box.set_width(xmax - xmin)
        selection_box.set_height(ymax - ymin)
        selection_box.set_visible(True)
        fig.canvas.draw_idle()
        box_mask = (
            (x >= xmin) & (x <= xmax) &
            (modified_y >= ymin) & (modified_y <= ymax) &
            (~np.isnan(modified_y))
        )
        if np.array_equal(selected_mask, box_mask):
            return
        selected_mask[:] = box_mask
        update_plot()

    fig.canvas.mpl_connect('key_press_event', on_key)
    fig.canvas.mpl_connect('button_press_event', on_press)
    fig.canvas.mpl_connect('motion_notify_event', on_motion)
    fig.canvas.mpl_connect('button_release_event', on_release)

    update_plot()
    plt.show()

    return modified_y

def main():
    import argparse
    import textwrap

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

    # arguments:
    # 1. data file path (required, first argument)
    # 2. output file path (required, second argument)
    # 3. optional: additional arguments for pandas read_csv (as key=value pairs)
    # 4. optional: y column names (defaults to all columns except index)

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

        data[y_col] = modify_plot(fig, ax, x, y)

        plt.close(fig)

    data.to_csv(args.output_file, **{k: eval(v) for k, v in (arg.split('=') for arg in args.pd_to_csv_args)})


if __name__ == '__main__':
    main()