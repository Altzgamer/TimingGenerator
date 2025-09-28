import heapq
import matplotlib.pyplot as plt
from collections import defaultdict
from openpyxl.styles import Border, Side, Alignment, PatternFill, Font
from openpyxl.utils import get_column_letter
from openpyxl import Workbook
import os
import heapq
import matplotlib.pyplot as plt
from collections import defaultdict

def compute_output(inputs_list, current_values):
    if not inputs_list:
        return 1
    and_val = 1
    for inp in inputs_list:
        and_val &= current_values[inp]
    return 0 if and_val == 1 else 1

def find_initial_state(n, graph, primaries):
    current = primaries.copy()
    for i in range(1, n + 1):
        current[f'D{i}'] = 1
    changed = True
    iterations = 0
    max_iterations = 150
    while changed and iterations < max_iterations:
        changed = False
        for i in range(1, n + 1):
            elem = f'D{i}'
            new_val = compute_output(graph[elem], current)
            if new_val != current[elem]:
                current[elem] = new_val
                changed = True
        iterations += 1
    if iterations == max_iterations:
        print("Warning: Initial state did not converge.")
    return current

def simulate_circuit():
    n = int(input("Количество элементов: "))
    m = int(input("Количество inv: "))
    graph = {}
    dependents = defaultdict(list)
    for i in range(1, n + 1):
        elem = f'D{i}'
        ins_str = input(f"{elem}: ")
        ins = ins_str.strip().split()
        graph[elem] = ins
        for inp in ins:
            dependents[inp].append(elem)

    num_columns_input = input("Количество тактов для симуляции(16): ").strip()
    num_columns = int(num_columns_input) if num_columns_input else 16

    primaries = {'C': 0, 'E1': 0, 'E2': 0}
    current = find_initial_state(n, graph, primaries)

    signals = [f'D{i}' for i in range(n-m, 0, -1)] + [f'D{i}' for i in range(n, n-m, -1)] + ['E2', 'E1', 'C']
    history = {sig: [(0, current[sig])] for sig in signals}

    half_period_c = 12
    max_time = num_columns * half_period_c

    events = []

    t, val_c = 0, 1
    while t <= max_time + half_period_c:
        heapq.heappush(events, (t, 'C', val_c, 'external', []))
        t += half_period_c
        val_c = 1 - val_c

    t, val_e1 = 12, 1
    while t <= max_time + 24:
        heapq.heappush(events, (t, 'E1', val_e1, 'external', []))
        t += 24
        val_e1 = 1 - val_e1

    t, val_e2 = 36, 1
    while t <= max_time + 48:
        heapq.heappush(events, (t, 'E2', val_e2, 'external', []))
        t += 48
        val_e2 = 1 - val_e2

    max_delays = {sig: {'0->1': (0, [], 0), '1->0': (0, [], 0)} for sig in signals if sig.startswith('D')}

    while events:
        t, sig, val, cause, path = heapq.heappop(events)
        if t > max_time:
            break
        if current[sig] == val:
            continue
        old_val = current[sig]
        current[sig] = val
        history[sig].append((t, val))

        if sig.startswith('D') and path:
            total_delay = sum(v for d, v in path)
            transition = f"{old_val}->{val}"
            takt = t // half_period_c + 1
            if total_delay > max_delays[sig][transition][0]:
                max_delays[sig][transition] = (total_delay, path.copy(), takt)

        process_list = dependents[sig]
        for elem in process_list:
            new_val = compute_output(graph[elem], current)
            if new_val != current[elem]:
                delay = 3 if new_val == 1 else 2
                new_path = path.copy() if path else []
                transition_str = f"t{int(not bool(new_val))}{new_val}{sig}={delay}"
                new_path.append((transition_str, delay))
                heapq.heappush(events, (t + delay, elem, new_val, sig, new_path))

    print("\nМаксимальные задержки для D-сигналов:")
    for sig in sorted(max_delays.keys()):
        for transition in ['0->1', '1->0']:
            delay, path, takt = max_delays[sig][transition]
            if delay > 0:
                path_str = ' + '.join([d for d, v in path])
                print(f"{sig} {transition} (такт {takt}): {path_str} = {delay} ns")

    for sig in history:
        last_t, last_v = history[sig][-1]
        if last_t < max_time:
            history[sig].append((max_time, last_v))

    signal_labels = []
    for sig in signals:
        if sig.startswith('D'):
            deps = graph[sig]
            label = f"{sig} ({' | '.join(deps)})" if deps else sig
        else:
            label = sig
        signal_labels.append(label)

    fig, ax = plt.subplots(figsize=(12, 8))
    signal_y = {}
    for i, sig in enumerate(signals):
        times, vals = zip(*history[sig])
        ax.step(times, [v + i * 2 for v in vals], where='post', label=signal_labels[i])
        signal_y[sig] = i * 2

    target_sigs = input("Введите элементы для построения линий задержек (например D8,D10): ")
    target_sigs = [sig.strip() for sig in target_sigs.split(',') if sig.strip()]

    import itertools
    colors = itertools.cycle(['red', 'blue', 'green', 'orange', 'purple', 'brown', 'cyan'])

    legend_lines = []
    legend_labels = []

    for target_sig in target_sigs:
        color = next(colors)
        for transition in ['0->1', '1->0']:
            delay, path, takt = max_delays.get(target_sig, {}).get(transition, (0, [], 0))
            if delay == 0:
                continue
            t_line = []
            y_line = []
            t_curr = (takt - 1) * half_period_c  # начало такта
            for d_str, d_val in path:
                sig_name = d_str[3:-2] if len(d_str) > 4 else d_str[3:-1]
                sig_name = sig_name if sig_name in signal_y else target_sig
                # начальная точка сегмента
                t_line.append(t_curr)
                y_line.append(signal_y[sig_name] + 0.5)
                t_curr += d_val
                # конечная точка сегмента
                t_line.append(t_curr)
                y_line.append(signal_y[sig_name] + 0.5)
            # добавляем **последнюю точку целевого сигнала**, чтобы ломаная доходила до момента перехода
            t_line.append((takt) * half_period_c)
            y_line.append(signal_y[target_sig] + 0.5)

            line, = ax.plot(t_line, y_line, color=color, linewidth=2)
            ax.text(t_line[-1], y_line[-1] + 0.2, f"{delay} ns", color=color)
            legend_lines.append(line)
            legend_labels.append(f"{target_sig} {transition} ({delay} ns)")

    ax.legend(legend_lines, legend_labels, loc='center left', bbox_to_anchor=(1.0, 0.5))

    ax.set_yticks([i * 2 + 0.5 for i in range(len(signals))])
    ax.set_yticklabels(signal_labels)
    ax.set_xlabel('Time (ns)')
    ax.set_title('Timing Diagram')
    ax.set_xticks(range(0, max_time + 1, 12))
    ax.set_xlim(0, max_time)
    ax.grid(True, which='both', axis='x')

    # Верхняя нумерация тактов
    top_ax = ax.twiny()
    column_width = max_time / num_columns
    top_ax.set_xticks([column_width * (i + 0.5) for i in range(num_columns)])
    top_ax.set_xticklabels([str(i + 1) for i in range(num_columns)])
    top_ax.set_xlim(0, max_time)

    plt.show()

    #------------------------------------------------------------------------ EXCEL

    wb = Workbook()
    ws = wb.active
    ws.title = "Timing Diagram"

    signal_row_height = 2
    column_block_width = 12
    fill_black = PatternFill(start_color="000000", end_color="000000", fill_type="solid")
    thin_border = Side(style='thin')

    for r in range(1, 1000):
        ws.row_dimensions[r].height = 14
    for c in range(1, 1000):
        ws.column_dimensions[get_column_letter(c)].width = 2

    def draw_outer_border(ws, start_row, start_col, rows, cols):
        for r in range(start_row, start_row + rows):
            for c in range(start_col, start_col + cols):
                cell = ws.cell(row=r, column=c)
                cell.border = Border()  # убираем стандартные границы
                top = bottom = left = right = None
                if r == start_row:
                    top = thin_border
                if r == start_row + rows - 1:
                    bottom = thin_border  # нижняя граница блока
                if c == start_col:
                    left = thin_border
                if c == start_col + cols - 1:
                    right = thin_border
                cell.border = Border(
                    top=top or Side(border_style=None),
                    bottom=bottom or Side(border_style=None),
                    left=left or Side(border_style=None),
                    right=right or Side(border_style=None)
                )

    for col_idx in range(num_columns):
        start_col = 13 + col_idx * column_block_width
        start_row = 1
        ws.merge_cells(start_row=start_row, start_column=start_col,
                       end_row=start_row + signal_row_height - 1,
                       end_column=start_col + column_block_width - 1)
        draw_outer_border(ws, start_row=start_row, start_col=start_col,
                          rows=signal_row_height, cols=column_block_width)
        cell = ws.cell(row=start_row, column=start_col)
        cell.value = str(col_idx + 1)
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.font = Font(size=14, bold=True)

    ordered_signals = ['C'] + signals[:-1][::-1]

    for sig_index, sig in enumerate(ordered_signals):
        row_start = 1 + signal_row_height + sig_index * signal_row_height
        col_start = 1
        # объединяем блок 2x12 для названия
        ws.merge_cells(start_row=row_start, start_column=col_start,
                       end_row=row_start + signal_row_height - 1, end_column=column_block_width)
        draw_outer_border(ws, start_row=row_start, start_col=col_start,
                          rows=signal_row_height, cols=column_block_width)
        cell = ws.cell(row=row_start, column=col_start)
        # формируем название с зависимостями
        if sig.startswith('D') and graph[sig]:
            cell.value = f"{sig}: ({' | '.join(graph[sig])})"
        else:
            cell.value = sig
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.font = Font(size=14, bold=True)

        for c in range(13, 13 + max_time + 1):
            r = row_start + signal_row_height - 1  # нижняя строка блока
            ws.cell(row=r, column=c).border = Border(
                bottom=thin_border,
                left=ws.cell(row=r, column=c).border.left,
                right=ws.cell(row=r, column=c).border.right,
                top=ws.cell(row=r, column=c).border.top
            )

        for t in range(max_time + 1):
            current_val = None
            for ts, val in history[sig]:
                if ts <= t:
                    current_val = val
                else:
                    break
            fill_col = 13 + t
            if current_val == 1:
                r = row_start + signal_row_height - 1
                ws.cell(row=r, column=fill_col).fill = fill_black

    max_row = 1 + signal_row_height + len(ordered_signals) * signal_row_height - 1
    max_col = 13 + max_time
    for r in range(1, max_row + 1):
        cell = ws.cell(row=r, column=max_col)
        cell.border = Border(
            top=cell.border.top,
            bottom=cell.border.bottom or thin_border,
            left=cell.border.left,
            right=thin_border
        )
    for c in range(1, max_col + 1):
        cell = ws.cell(row=max_row, column=c)
        cell.border = Border(
            top=cell.border.top,
            bottom=thin_border,
            left=cell.border.left,
            right=cell.border.right
        )

    filename = os.path.join(os.path.dirname(__file__), "timing_diagram.xlsx")
    wb.save(filename)
    print(f"Excel файл сохранен: {filename}")

simulate_circuit()
