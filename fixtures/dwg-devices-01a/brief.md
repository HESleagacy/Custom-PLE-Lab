# Device take-off, Fernhill Library, level 1

`/app/inputs/drawings.pdf` holds the electrical drawings of level 1. Count the devices that have to be supplied,
room by room, compare your count with the device schedule on sheet E-601, and work out what to order. The notes
on sheet E-001 say what counts. The purchasing rules are in `/app/inputs/purchasing.md`.

## What to deliver

1. `/app/out/device_count.csv` with the columns `room,duplex,gfci,quad,data,floor_box` and one row for every room from 100 to 114. Write 0 where nothing is to be supplied.

2. `/app/out/differences.csv` with the columns `room,device,schedule_qty,drawing_qty` and one row for every quantity in the schedule that differs from your count. Use the device
   names of the first file. Leave out quantities that agree.

3. `/app/out/order.csv` with the columns `device,count,spares,cartons,order_qty` and one row per device.

Finish with a short message that gives the total number of cartons.
