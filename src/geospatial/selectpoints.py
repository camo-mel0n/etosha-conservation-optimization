# import os
# import csv
# import matplotlib.pyplot as plt
# import matplotlib.image as mpimg

# # Put your map image in the same folder and change this if needed
# IMAGE_FILE = "data/raw/etosha_map.jpg"

# # Output CSV file names
# BOUNDARY_CSV = "data/raw/boundary_vertices.csv"
# WATERHOLES_CSV = "data/raw/waterholes.csv"
# ROADS_CSV = "data/raw/roads.csv"
# CAMPS_CSV = "data/raw/camps.csv"

# # Storage
# boundary_points = []
# waterhole_points = []
# camp_points = []
# road_points = []  # each item: (road_id, order, x, y)

# # State
# current_mode = "boundary"
# current_road_id = "A"
# current_road_order = 1

# # Undo support
# click_history = []  # tuples like ("boundary", index)

# # Optional fixed camp names in the order you plan to click them
# DEFAULT_CAMP_NAMES = [
#     "Okaukuejo",
#     "Halali",
#     "Namutoni",
#     "Olifantsrus",
#     "Onkoshi",
#     "Dolomite",
# ]


# def next_road_id(road_id):
#     if len(road_id) == 1 and road_id.isalpha() and road_id.upper() != "Z":
#         return chr(ord(road_id.upper()) + 1)
#     return road_id + "_next"


# def save_csv_files():
#     # Save boundary file only if points exist
#     if boundary_points:
#         with open(BOUNDARY_CSV, "w", newline="") as f:
#             writer = csv.writer(f)
#             writer.writerow(["order", "x", "y"])
#             for i, (x, y) in enumerate(boundary_points, start=1):
#                 writer.writerow([i, x, y])
#         print(f"Saved {BOUNDARY_CSV}")

#     # Save waterholes file only if points exist
#     if waterhole_points:
#         with open(WATERHOLES_CSV, "w", newline="") as f:
#             writer = csv.writer(f)
#             writer.writerow(["id", "name", "x", "y"])
#             for i, (x, y) in enumerate(waterhole_points, start=1):
#                 writer.writerow([i, f"WH{i}", x, y])
#         print(f"Saved {WATERHOLES_CSV}")

#     # Save camps file only if points exist
#     if camp_points:
#         with open(CAMPS_CSV, "w", newline="") as f:
#             writer = csv.writer(f)
#             writer.writerow(["id", "name", "x", "y"])
#             for i, (x, y) in enumerate(camp_points, start=1):
#                 if i <= len(DEFAULT_CAMP_NAMES):
#                     name = DEFAULT_CAMP_NAMES[i - 1]
#                 else:
#                     name = f"Camp{i}"
#                 writer.writerow([i, name, x, y])
#         print(f"Saved {CAMPS_CSV}")

#     # Save roads file only if points exist
#     if road_points:
#         with open(ROADS_CSV, "w", newline="") as f:
#             writer = csv.writer(f)
#             writer.writerow(["road_id", "order", "x", "y"])
#             for road_id, order, x, y in road_points:
#                 writer.writerow([road_id, order, x, y])
#         print(f"Saved {ROADS_CSV}")


# def redraw(ax, fig, img, coord_text, mode_text, help_text):
#     ax.clear()
#     ax.imshow(img)
#     ax.set_title("Point Picker")
#     ax.set_xlabel("x")
#     ax.set_ylabel("y")

#     # Image coordinates: origin at top-left
#     ax.set_xlim(0, img.shape[1])
#     ax.set_ylim(img.shape[0], 0)

#     # Boundary points
#     if boundary_points:
#         xs = [p[0] for p in boundary_points]
#         ys = [p[1] for p in boundary_points]
#         ax.plot(
#             xs, ys, marker="o", linestyle="-", linewidth=1.2, markersize=4, color="blue"
#         )
#         for i, (x, y) in enumerate(boundary_points, start=1):
#             ax.text(x + 4, y + 4, f"B{i}", color="blue", fontsize=8)

#     # Waterholes
#     if waterhole_points:
#         xs = [p[0] for p in waterhole_points]
#         ys = [p[1] for p in waterhole_points]
#         ax.plot(xs, ys, marker="o", linestyle="None", markersize=5, color="red")
#         for i, (x, y) in enumerate(waterhole_points, start=1):
#             ax.text(x + 4, y + 4, f"W{i}", color="red", fontsize=8)

#     # Camps
#     if camp_points:
#         xs = [p[0] for p in camp_points]
#         ys = [p[1] for p in camp_points]
#         ax.plot(xs, ys, marker="o", linestyle="None", markersize=6, color="purple")
#         for i, (x, y) in enumerate(camp_points, start=1):
#             if i <= len(DEFAULT_CAMP_NAMES):
#                 label = DEFAULT_CAMP_NAMES[i - 1]
#             else:
#                 label = f"C{i}"
#             ax.text(x + 4, y + 4, label, color="purple", fontsize=8)

#     # Roads grouped by road_id
#     roads_grouped = {}
#     for road_id, order, x, y in road_points:
#         roads_grouped.setdefault(road_id, []).append((order, x, y))

#     for road_id, pts in roads_grouped.items():
#         pts_sorted = sorted(pts, key=lambda t: t[0])
#         xs = [p[1] for p in pts_sorted]
#         ys = [p[2] for p in pts_sorted]
#         ax.plot(
#             xs,
#             ys,
#             marker="o",
#             linestyle="-",
#             linewidth=1.0,
#             markersize=4,
#             color="green",
#         )
#         for order, x, y in pts_sorted:
#             ax.text(x + 4, y + 4, f"{road_id}{order}", color="green", fontsize=8)

#     coord_text = ax.text(
#         0.02,
#         0.98,
#         coord_text.get_text(),
#         transform=ax.transAxes,
#         fontsize=11,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="white", alpha=0.85),
#     )

#     mode_label = f"MODE: {current_mode.upper()}"
#     if current_mode == "road":
#         mode_label += f" | current road: {current_road_id}"

#     mode_text = ax.text(
#         0.02,
#         0.91,
#         mode_label,
#         transform=ax.transAxes,
#         fontsize=11,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.9),
#     )

#     help_text = ax.text(
#         0.02,
#         0.84,
#         "Keys: b=boundary, w=waterhole, p=camp, r=road, n=next road, c=undo last, q=quit",
#         transform=ax.transAxes,
#         fontsize=9,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="whitesmoke", alpha=0.9),
#     )

#     fig.canvas.draw_idle()
#     return coord_text, mode_text, help_text


# def main():
#     global current_mode, current_road_id, current_road_order

#     if not os.path.exists(IMAGE_FILE):
#         print(f"Image file not found: {IMAGE_FILE}")
#         return

#     img = mpimg.imread(IMAGE_FILE)

#     fig, ax = plt.subplots(figsize=(13, 8))
#     ax.imshow(img)
#     ax.set_title("Point Picker")
#     ax.set_xlabel("x")
#     ax.set_ylabel("y")
#     ax.set_xlim(0, img.shape[1])
#     ax.set_ylim(img.shape[0], 0)

#     coord_text = ax.text(
#         0.02,
#         0.98,
#         "x=?, y=?",
#         transform=ax.transAxes,
#         fontsize=11,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="white", alpha=0.85),
#     )

#     mode_text = ax.text(
#         0.02,
#         0.91,
#         f"MODE: {current_mode.upper()}",
#         transform=ax.transAxes,
#         fontsize=11,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.9),
#     )

#     help_text = ax.text(
#         0.02,
#         0.84,
#         "Keys: b=boundary, w=waterhole, p=camp, r=road, n=next road, c=undo last, q=quit",
#         transform=ax.transAxes,
#         fontsize=9,
#         verticalalignment="top",
#         bbox=dict(boxstyle="round", facecolor="whitesmoke", alpha=0.9),
#     )

#     def on_move(event):
#         nonlocal coord_text
#         if event.inaxes != ax or event.xdata is None or event.ydata is None:
#             return
#         x = int(round(event.xdata))
#         y = int(round(event.ydata))
#         coord_text.set_text(f"x={x}, y={y}")
#         fig.canvas.draw_idle()

#     def on_click(event):
#         nonlocal coord_text, mode_text, help_text
#         global current_road_order

#         if event.inaxes != ax or event.xdata is None or event.ydata is None:
#             return

#         x = int(round(event.xdata))
#         y = int(round(event.ydata))

#         if current_mode == "boundary":
#             boundary_points.append((x, y))
#             click_history.append(("boundary", len(boundary_points) - 1))
#             print(f"Boundary point {len(boundary_points)}: x={x}, y={y}")

#         elif current_mode == "waterhole":
#             waterhole_points.append((x, y))
#             click_history.append(("waterhole", len(waterhole_points) - 1))
#             print(f"Waterhole point {len(waterhole_points)}: x={x}, y={y}")

#         elif current_mode == "camp":
#             camp_points.append((x, y))
#             click_history.append(("camp", len(camp_points) - 1))
#             i = len(camp_points)
#             if i <= len(DEFAULT_CAMP_NAMES):
#                 label = DEFAULT_CAMP_NAMES[i - 1]
#             else:
#                 label = f"Camp{i}"
#             print(f"Camp {label}: x={x}, y={y}")

#         elif current_mode == "road":
#             road_points.append((current_road_id, current_road_order, x, y))
#             click_history.append(("road", len(road_points) - 1))
#             print(f"Road {current_road_id}, point {current_road_order}: x={x}, y={y}")
#             current_road_order += 1

#         coord_text, mode_text, help_text = redraw(
#             ax, fig, img, coord_text, mode_text, help_text
#         )

#     def on_key(event):
#         nonlocal coord_text, mode_text, help_text
#         global current_mode, current_road_id, current_road_order

#         if event.key == "b":
#             current_mode = "boundary"
#             print("\nSwitched to BOUNDARY mode")
#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "w":
#             current_mode = "waterhole"
#             print("\nSwitched to WATERHOLE mode")
#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "p":
#             current_mode = "camp"
#             print("\nSwitched to CAMP mode")
#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "r":
#             current_mode = "road"
#             print(f"\nSwitched to ROAD mode | current road = {current_road_id}")
#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "n":
#             current_road_id = next_road_id(current_road_id)
#             current_road_order = 1
#             print(f"\nStarted new road: {current_road_id}")
#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "c":
#             if not click_history:
#                 print("Nothing to undo.")
#                 return

#             last_type, _ = click_history.pop()

#             if last_type == "boundary" and boundary_points:
#                 removed = boundary_points.pop()
#                 print(f"Removed boundary point: {removed}")

#             elif last_type == "waterhole" and waterhole_points:
#                 removed = waterhole_points.pop()
#                 print(f"Removed waterhole point: {removed}")

#             elif last_type == "camp" and camp_points:
#                 removed = camp_points.pop()
#                 print(f"Removed camp point: {removed}")

#             elif last_type == "road" and road_points:
#                 removed = road_points.pop()
#                 print(f"Removed road point: {removed}")
#                 same_road = [p for p in road_points if p[0] == current_road_id]
#                 current_road_order = len(same_road) + 1

#             coord_text, mode_text, help_text = redraw(
#                 ax, fig, img, coord_text, mode_text, help_text
#             )

#         elif event.key == "q":
#             plt.close(fig)

#     fig.canvas.mpl_connect("motion_notify_event", on_move)
#     fig.canvas.mpl_connect("button_press_event", on_click)
#     fig.canvas.mpl_connect("key_press_event", on_key)

#     plt.tight_layout()
#     plt.show()

#     save_csv_files()


# if __name__ == "__main__":
#     main()
import os
import csv
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

# Put your map image in the same folder and change this if needed
IMAGE_FILE = "data/raw/etosha_map.jpg"

# Output CSV file names
BOUNDARY_CSV = "data/raw/boundary_vertices.csv"
WATERHOLES_CSV = "data/raw/waterholes.csv"
ROADS_CSV = "data/raw/roads.csv"
CAMPS_CSV = "data/raw/camps.csv"

# Storage
boundary_points = []
waterhole_points = []
camp_points = []
road_points = []  # each item: (road_id, order, x, y)

# State
current_mode = "boundary"
current_road_id = "A"
current_road_order = 1

# Undo support
click_history = []  # tuples like ("boundary", index)

# Optional fixed camp names in the order you plan to click them
DEFAULT_CAMP_NAMES = [
    "Okaukuejo",
    "Halali",
    "Namutoni",
    "Olifantsrus",
    "Onkoshi",
    "Dolomite",
]

ZOOM_SCALE = 1.2


def next_road_id(road_id):
    if len(road_id) == 1 and road_id.isalpha() and road_id.upper() != "Z":
        return chr(ord(road_id.upper()) + 1)
    return road_id + "_next"


def save_csv_files():
    # Save boundary file only if points exist
    if boundary_points:
        with open(BOUNDARY_CSV, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["order", "x", "y"])
            for i, (x, y) in enumerate(boundary_points, start=1):
                writer.writerow([i, x, y])
        print(f"Saved {BOUNDARY_CSV}")

    # Save waterholes file only if points exist
    if waterhole_points:
        with open(WATERHOLES_CSV, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "name", "x", "y"])
            for i, (x, y) in enumerate(waterhole_points, start=1):
                writer.writerow([i, f"WH{i}", x, y])
        print(f"Saved {WATERHOLES_CSV}")

    # Save camps file only if points exist
    if camp_points:
        with open(CAMPS_CSV, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "name", "x", "y"])
            for i, (x, y) in enumerate(camp_points, start=1):
                if i <= len(DEFAULT_CAMP_NAMES):
                    name = DEFAULT_CAMP_NAMES[i - 1]
                else:
                    name = f"Camp{i}"
                writer.writerow([i, name, x, y])
        print(f"Saved {CAMPS_CSV}")

    # Save roads file only if points exist
    if road_points:
        with open(ROADS_CSV, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["road_id", "order", "x", "y"])
            for road_id, order, x, y in road_points:
                writer.writerow([road_id, order, x, y])
        print(f"Saved {ROADS_CSV}")


def redraw(ax, fig, img, coord_text, mode_text, help_text):
    ax.clear()
    ax.imshow(img)
    ax.set_title("Point Picker")
    ax.set_xlabel("x")
    ax.set_ylabel("y")

    # Image coordinates: origin at top-left
    ax.set_xlim(0, img.shape[1])
    ax.set_ylim(img.shape[0], 0)

    # Boundary points
    if boundary_points:
        xs = [p[0] for p in boundary_points]
        ys = [p[1] for p in boundary_points]
        ax.plot(
            xs, ys, marker="o", linestyle="-", linewidth=1.2, markersize=4, color="blue"
        )
        for i, (x, y) in enumerate(boundary_points, start=1):
            ax.text(x + 4, y + 4, f"B{i}", color="blue", fontsize=8)

    # Waterholes
    if waterhole_points:
        xs = [p[0] for p in waterhole_points]
        ys = [p[1] for p in waterhole_points]
        ax.plot(xs, ys, marker="o", linestyle="None", markersize=5, color="red")
        for i, (x, y) in enumerate(waterhole_points, start=1):
            ax.text(x + 4, y + 4, f"W{i}", color="red", fontsize=8)

    # Camps
    if camp_points:
        xs = [p[0] for p in camp_points]
        ys = [p[1] for p in camp_points]
        ax.plot(xs, ys, marker="o", linestyle="None", markersize=6, color="purple")
        for i, (x, y) in enumerate(camp_points, start=1):
            if i <= len(DEFAULT_CAMP_NAMES):
                label = DEFAULT_CAMP_NAMES[i - 1]
            else:
                label = f"C{i}"
            ax.text(x + 4, y + 4, label, color="purple", fontsize=8)

    # Roads grouped by road_id
    roads_grouped = {}
    for road_id, order, x, y in road_points:
        roads_grouped.setdefault(road_id, []).append((order, x, y))

    for road_id, pts in roads_grouped.items():
        pts_sorted = sorted(pts, key=lambda t: t[0])
        xs = [p[1] for p in pts_sorted]
        ys = [p[2] for p in pts_sorted]
        ax.plot(
            xs,
            ys,
            marker="o",
            linestyle="-",
            linewidth=1.0,
            markersize=4,
            color="green",
        )
        for order, x, y in pts_sorted:
            ax.text(x + 4, y + 4, f"{road_id}{order}", color="green", fontsize=8)

    coord_text = ax.text(
        0.02,
        0.98,
        coord_text.get_text(),
        transform=ax.transAxes,
        fontsize=11,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.85),
    )

    mode_label = f"MODE: {current_mode.upper()}"
    if current_mode == "road":
        mode_label += f" | current road: {current_road_id}"

    mode_text = ax.text(
        0.02,
        0.91,
        mode_label,
        transform=ax.transAxes,
        fontsize=11,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.9),
    )

    help_text = ax.text(
        0.02,
        0.84,
        "Keys: b=boundary, w=waterhole, p=camp, r=road, n=next road, c=undo last, q=quit",
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="whitesmoke", alpha=0.9),
    )

    fig.canvas.draw_idle()
    return coord_text, mode_text, help_text


def main():
    global current_mode, current_road_id, current_road_order

    if not os.path.exists(IMAGE_FILE):
        print(f"Image file not found: {IMAGE_FILE}")
        return

    img = mpimg.imread(IMAGE_FILE)

    fig, ax = plt.subplots(figsize=(13, 8))
    ax.imshow(img)
    ax.set_title("Point Picker")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_xlim(0, img.shape[1])
    ax.set_ylim(img.shape[0], 0)

    coord_text = ax.text(
        0.02,
        0.98,
        "x=?, y=?",
        transform=ax.transAxes,
        fontsize=11,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.85),
    )

    mode_text = ax.text(
        0.02,
        0.91,
        f"MODE: {current_mode.upper()}",
        transform=ax.transAxes,
        fontsize=11,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.9),
    )

    help_text = ax.text(
        0.02,
        0.84,
        "Keys: b=boundary, w=waterhole, p=camp, r=road, n=next road, c=undo last, q=quit",
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="whitesmoke", alpha=0.9),
    )

    def on_move(event):
        nonlocal coord_text
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return
        x = int(round(event.xdata))
        y = int(round(event.ydata))
        coord_text.set_text(f"x={x}, y={y}")
        fig.canvas.draw_idle()

    def on_click(event):
        nonlocal coord_text, mode_text, help_text
        global current_road_order

        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return

        x = int(round(event.xdata))
        y = int(round(event.ydata))

        if current_mode == "boundary":
            boundary_points.append((x, y))
            click_history.append(("boundary", len(boundary_points) - 1))
            print(f"Boundary point {len(boundary_points)}: x={x}, y={y}")

        elif current_mode == "waterhole":
            waterhole_points.append((x, y))
            click_history.append(("waterhole", len(waterhole_points) - 1))
            print(f"Waterhole point {len(waterhole_points)}: x={x}, y={y}")

        elif current_mode == "camp":
            camp_points.append((x, y))
            click_history.append(("camp", len(camp_points) - 1))
            i = len(camp_points)
            if i <= len(DEFAULT_CAMP_NAMES):
                label = DEFAULT_CAMP_NAMES[i - 1]
            else:
                label = f"Camp{i}"
            print(f"Camp {label}: x={x}, y={y}")

        elif current_mode == "road":
            road_points.append((current_road_id, current_road_order, x, y))
            click_history.append(("road", len(road_points) - 1))
            print(f"Road {current_road_id}, point {current_road_order}: x={x}, y={y}")
            current_road_order += 1

        coord_text, mode_text, help_text = redraw(
            ax, fig, img, coord_text, mode_text, help_text
        )

    def on_scroll(event):
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return

        cur_xlim = ax.get_xlim()
        cur_ylim = ax.get_ylim()

        xdata = event.xdata
        ydata = event.ydata

        if event.button == "up":
            scale_factor = 1 / ZOOM_SCALE
        elif event.button == "down":
            scale_factor = ZOOM_SCALE
        else:
            scale_factor = 1

        new_width = (cur_xlim[1] - cur_xlim[0]) * scale_factor
        new_height = (cur_ylim[1] - cur_ylim[0]) * scale_factor

        relx = (xdata - cur_xlim[0]) / (cur_xlim[1] - cur_xlim[0])
        rely = (ydata - cur_ylim[0]) / (cur_ylim[1] - cur_ylim[0])

        ax.set_xlim([xdata - new_width * relx, xdata + new_width * (1 - relx)])
        ax.set_ylim([ydata - new_height * rely, ydata + new_height * (1 - rely)])
        fig.canvas.draw_idle()

    def on_key(event):
        nonlocal coord_text, mode_text, help_text
        global current_mode, current_road_id, current_road_order

        if event.key == "b":
            current_mode = "boundary"
            print("\nSwitched to BOUNDARY mode")
            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "w":
            current_mode = "waterhole"
            print("\nSwitched to WATERHOLE mode")
            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "p":
            current_mode = "camp"
            print("\nSwitched to CAMP mode")
            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "r":
            current_mode = "road"
            print(f"\nSwitched to ROAD mode | current road = {current_road_id}")
            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "n":
            current_road_id = next_road_id(current_road_id)
            current_road_order = 1
            print(f"\nStarted new road: {current_road_id}")
            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "c":
            if not click_history:
                print("Nothing to undo.")
                return

            last_type, _ = click_history.pop()

            if last_type == "boundary" and boundary_points:
                removed = boundary_points.pop()
                print(f"Removed boundary point: {removed}")

            elif last_type == "waterhole" and waterhole_points:
                removed = waterhole_points.pop()
                print(f"Removed waterhole point: {removed}")

            elif last_type == "camp" and camp_points:
                removed = camp_points.pop()
                print(f"Removed camp point: {removed}")

            elif last_type == "road" and road_points:
                removed = road_points.pop()
                print(f"Removed road point: {removed}")
                same_road = [p for p in road_points if p[0] == current_road_id]
                current_road_order = len(same_road) + 1

            coord_text, mode_text, help_text = redraw(
                ax, fig, img, coord_text, mode_text, help_text
            )

        elif event.key == "q":
            plt.close(fig)

    fig.canvas.mpl_connect("motion_notify_event", on_move)
    fig.canvas.mpl_connect("button_press_event", on_click)
    fig.canvas.mpl_connect("scroll_event", on_scroll)
    fig.canvas.mpl_connect("key_press_event", on_key)

    plt.tight_layout()
    plt.show()

    save_csv_files()


if __name__ == "__main__":
    main()
