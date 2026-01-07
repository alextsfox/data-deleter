"""
data_deleter.py
Author: Alexander Fox
Created: January 2026
"""

import time, argparse, textwrap
import matplotlib.pyplot as plt
from matplotlib.dates import date2num
import pandas as pd
import numpy as np

CLICK_THRESHOLD = 85  # threshold (milliseconds) to distinguish click vs drag
PICKER_RADIUS = 5       # "fudge factor" radius (pixels) to detect clicks
MARKER_SIZE = 5      # size of scatter plot markers
SELECTION_SIZE = 35  # size of selected scatter plot markers
DEFAULT_COLOR = np.array([0.121, 0.466, 0.705, 0.35])
SELECTION_COLOR = np.array([1.0, 0.4, 0.0, 1.0])

EXTRA_MARKER_KWARGS = {}  # extra kwargs to pass to scatter plot markers, e.g. alpha or edgecolor.
NAN_COLOR = np.array([0.8, 0.8, 0.8, 0.3])

class InteractivePlot:
    def __init__(self, fig, ax, x, y):
        # plotting elements
        self.fig = fig
        self.ax = ax

        # data
        self.x = np.atleast_1d(x)
        self.y = np.atleast_1d(y)
        self.modified_y = self.y.copy()
        self.selected_mask = np.zeros_like(self.y, dtype=bool)
        self.x_is_date = np.issubdtype(self.x.dtype, np.datetime64)

        # plot elements
        self.scatter = ax.scatter(
            self.x, self.modified_y, 
            s=MARKER_SIZE, picker=PICKER_RADIUS, **EXTRA_MARKER_KWARGS
        )
        self.offsets = self.scatter.get_offsets()
        self.colors = np.tile(DEFAULT_COLOR, (self.x.shape[0], 1))

        # rectangle used for click+drag selection
        self.selection_box = plt.Rectangle(
            (0, 0), 0, 0, 
            fill=False, edgecolor='0.4', linestyle='--', linewidth=1.2, visible=False
        )
        self.ax.add_patch(self.selection_box)
        self.drag_state = {'start_loc': None, 'start_time': None}

        # helpers for time selection mode
        self.time_lines = (
            self.ax.axvline(0, color='crimson', linestyle='--', linewidth=1.2, visible=False),
            self.ax.axvline(0, color='orange', linestyle='--', linewidth=1.2, visible=False),
        )
        self.mode_text = fig.text(0.02, 0.95, '', color='crimson', fontsize=10,
                            ha='left', va='top', transform=fig.transFigure)
        self.time_select = {'start_loc': None, 'lines': self.time_lines, 'active': False}

    def update_plot(self, needs_draw=True):
        self.offsets[:, 1] = self.modified_y
        self.scatter.set_offsets(self.offsets)
        self.colors[:] = DEFAULT_COLOR
        
        nan_mask = np.isnan(self.modified_y)
        self.colors[nan_mask] = NAN_COLOR

        if self.selected_mask.any():
            highlight_mask = self.selected_mask & ~nan_mask  # don't highlight NaNs
            self.colors[highlight_mask] = SELECTION_COLOR
        self.scatter.set_facecolors(self.colors)
        self.scatter.set_sizes(
            np.where(self.selected_mask, SELECTION_SIZE, MARKER_SIZE)
        )

        if needs_draw: 
            self.fig.canvas.draw_idle()
    
    def cancel_time_mode(self):
        self.time_select['active'] = False
        self.time_select['start_loc'] = None
        self.mode_text.set_text('')
        for line in self.time_select['lines']:
            line.set_visible(False)
        self.fig.canvas.draw_idle()

    def cancel_drag_mode(self):
        self.drag_state['start_loc'] = None
        self.drag_state['start_time'] = None
        self.selection_box.set_visible(False)
        self.fig.canvas.draw_idle()
    
    def handle_time_click(self, event):
        """Handle clicks in time selection mode. Returns True if the event was handled."""
        if not self.time_select['active']: 
            return False

        # check for valid click
        if event.inaxes != self.ax or event.button not in {1, None} or event.xdata is None:
            return True
        
        # first click sets the start marker
        if self.time_select['start_loc'] is None:
            self.time_select['start_loc'] = event.xdata
            start_line = self.time_select['lines'][0]
            start_line.set_xdata([event.xdata, event.xdata])
            start_line.set_visible(True)
            self.mode_text.set_text('Time selection: click end time')
            self.fig.canvas.draw_idle()
            return True
        
        # second click finalizes the window
        start_val = self.time_select['start_loc']
        end_val = event.xdata
        xmin, xmax = sorted((start_val, end_val))
        
        # i'm confused why we don't just get None here
        start_line, end_line = self.time_select['lines']

        start_line.set_xdata([xmin, xmin])
        start_line.set_visible(True)
        end_line.set_xdata([xmax, xmax])
        end_line.set_visible(True)
        self.mode_text.set_text('')
        self.time_select['active'] = False
        self.time_select['start_loc'] = None
        self.fig.canvas.draw_idle()

        # update selected mask
        if self.x_is_date:
            mask = (date2num(self.x) >= xmin) & (date2num(self.x) <= xmax) & (~np.isnan(self.modified_y))
        else:
            mask = (self.x >= xmin) & (self.x <= xmax) & (~np.isnan(self.modified_y))
        if not np.array_equal(self.selected_mask, mask):
            self.selected_mask[:] = mask
            self.update_plot()
        
        return True 
    
    def select_single_point(self, event):
        contains, info = self.scatter.contains(event)
        if not contains:
            return
        
        # in the case that multiple overlapping points are returned, choose the first non-nan value
        for idx in info.get('ind', []):
            if np.isnan(self.modified_y[idx]):
                continue
            if self.selected_mask[idx]:
                return  # nothing changed
            self.selected_mask[:] = False
            self.selected_mask[idx] = True
            if self.selection_box.get_visible():
                self.selection_box.set_visible(False)
            self.update_plot()
            return
        
    def on_key(self, event):
        match event.key:
            case 't':
                if self.time_select['active']:
                    self.cancel_time_mode()
                    self.cancel_drag_mode()
                    self.selected_mask[:] = False
                else:
                    self.cancel_drag_mode()
                    self.selected_mask[:] = False
                    self.time_select['active'] = True
                    self.time_select['start_loc'] = None
                    for line in self.time_select['lines']:
                        line.set_visible(False)
                    self.mode_text.set_text('Time selection: click start time')
                    self.fig.canvas.draw_idle()
            
            case 'r':
                self.modified_y[:] = self.y
                self.selected_mask[:] = False
                self.cancel_time_mode()
                self.cancel_drag_mode()
            
            case 'delete' | 'backspace':
                if self.selected_mask.any():
                    self.modified_y[self.selected_mask] = np.nan
                    self.selected_mask[:] = False
                    self.cancel_time_mode()
                    self.cancel_drag_mode()
            
            case _:
                return  # unhandled key
        
        self.update_plot()

    def on_press(self, event):
        """on the initiation of a mouse press, start tracking for box selection or single point seleciton."""
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return

        # do nothing if in time selection mode
        if self.handle_time_click(event):
            return
        
        # start of box
        self.drag_state['start_loc'] = (event.xdata, event.ydata)

        # time the press for distinguishing click vs drag
        self.drag_state['start_time'] = time.perf_counter()
        self.selection_box.set_visible(False)

    def on_release(self, event):
        """on the release of a mouse press, either finalize box selection or select single point"""
        if self.drag_state['start_loc'] is None:
            return  # nothing to do, mouse was released without being pressed?
        
        # reset drag state
        press_duration = 0.0
        if self.drag_state['start_time'] is not None:
            press_duration = time.perf_counter() - self.drag_state['start_time']
        x0, y0 = self.drag_state['start_loc']
        x1 = event.xdata if event.xdata is not None else x0
        y1 = event.ydata if event.ydata is not None else y0

        self.drag_state['start_loc'] = None
        self.drag_state['start_time'] = None

        # if elapsed time is below threshold or the mouse didn't move, do a single point selection
        xrange, yrange = self.ax.get_xlim(), self.ax.get_ylim()
        xrange = xrange[1] - xrange[0]
        yrange = yrange[1] - yrange[0]
        if (
            press_duration < CLICK_THRESHOLD/1000.0 
            or (abs(x1 - x0)/xrange < 0.0001 and abs(y1 - y0)/yrange < 0.0001)
        ):
            self.cancel_drag_mode()
            self.cancel_time_mode()
            self.select_single_point(event)
            return

        # finalize box selection
        self.cancel_time_mode()
        xmin, xmax = sorted((x0, x1))
        ymin, ymax = sorted((y0, y1))
        self.selection_box.set_xy((xmin, ymin))
        self.selection_box.set_width(xmax - xmin)
        self.selection_box.set_height(ymax - ymin)
        self.selection_box.set_visible(True)

        self.fig.canvas.draw_idle()

        if self.x_is_date:
            mask = (
                (date2num(self.x) >= xmin) & (date2num(self.x) <= xmax) &
                (self.modified_y >= ymin) & (self.modified_y <= ymax) &
                (~np.isnan(self.modified_y))
            )
        else:
            mask = (
                (self.x >= xmin) & (self.x <= xmax) &
                (self.modified_y >= ymin) & (self.modified_y <= ymax) &
                (~np.isnan(self.modified_y))
            )
        if np.array_equal(self.selected_mask, mask):
            return  # nothing changed
        self.selected_mask[:] = mask
        self.update_plot()

def run_interactive_plot(fig, ax, x, y):
    plot = InteractivePlot(fig, ax, x, y)

    plot.fig.canvas.mpl_connect('key_press_event', plot.on_key)
    plot.fig.canvas.mpl_connect('button_press_event', plot.on_press)
    plot.fig.canvas.mpl_connect('button_release_event', plot.on_release)

    plot.update_plot(needs_draw=True)

    plt.show()

    return plot.modified_y


def main():
    parser = argparse.ArgumentParser(description='Interactive matplotlib cursor for selecting and modifying data points.')

    parser.add_argument('data_file', type=str, help='Path to the input data file (CSV format).')
    parser.add_argument('output_file', type=str, help='Path to the output data file (CSV format). If the file exists, it will be overwritten.')
    parser.add_argument('--y_cols', nargs='*', default=None, help='Names of y columns in the csv file to modify. If not provided, all data columns will be used.')
    parser.add_argument('--pd_read_csv_kwargs', nargs='*', default=[], help='Additional arguments for pandas read_csv as key=value pairs. Providing index_col is recommended, as this determines the x-axis in all plots.')
    parser.add_argument('--pd_to_csv_kwargs', nargs='*', default=[], help='Additional arguments for pandas to_csv as key=value pairs.')
    
    args = parser.parse_args()

    data = pd.read_csv(args.data_file, **{k: eval(v) for k, v in (arg.split('=') for arg in args.pd_read_csv_kwargs)})
    y_cols = args.y_cols if args.y_cols is not None else [col for col in data.columns if col != data.index.name]

    for y_col in y_cols:
        x = data.index.values
        y = data[y_col].values.astype(float)

        fig, ax = plt.subplots()
        ax.set_xlabel(data.index.name if data.index.name is not None else 'Index')
        ax.set_ylabel(y_col)

        ax.set_xlim(x.min(), x.max())

        data[y_col] = run_interactive_plot(fig, ax, x, y)

        plt.close(fig)

    data.to_csv(args.output_file, **{k: eval(v) for k, v in (arg.split('=') for arg in args.pd_to_csv_kwargs)})

if __name__ == '__main__':
    main()




        


