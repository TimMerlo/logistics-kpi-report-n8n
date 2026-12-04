-- Logistics KPI report: schema + 320 FAKE shipments over the last 12 full weeks.
-- Run once in the Supabase SQL Editor. All names, AWBs and numbers are invented.
-- Dates are relative to today, so the demo always looks current.

drop view if exists weekly_kpi, lane_kpi;
drop table if exists shipments;

create table shipments (
  id              bigint generated always as identity primary key,
  awb             text         not null,
  customer        text         not null,
  origin          text         not null,
  destination     text         not null,
  ship_date       date         not null,
  planned_arrival date         not null,
  actual_arrival  date,                       -- null = still in transit
  weight_kg       numeric(8,1) not null,
  cost_usd        numeric(10,2) not null,
  status          text         not null check (status in ('delivered','in_transit'))
);

with base as (
  select g,
         floor(random()*6)::int  as lane_i,
         floor(random()*8)::int  as cust_i,
         floor(random()*84)::int as day_off,
         random()                as w_r,
         random()                as delay_r
  from generate_series(1, 320) g
),
lanes(i, o, d, transit_days) as (
  values (0,'GYD','FRA',3),(1,'GYD','LHR',3),(2,'GYD','IST',1),
         (3,'GYD','DXB',2),(4,'FRA','GYD',3),(5,'LHR','GYD',3)
),
calc as (
  select b.g, l.o, l.d, l.transit_days, l.i as lane_i,
         (array['Acme Aero','Northwind Parts','Blue Sky MRO','Example Logistics',
                'Sample Freight','Demo Airlines','Orbit Supply','Globex Cargo'])[b.cust_i + 1] as customer,
         (date_trunc('week', current_date)::date - 84 + b.day_off) as ship_date,
         round((10 + b.w_r * b.w_r * 900)::numeric, 1) as weight_kg,
         b.delay_r
  from base b join lanes l on l.i = b.lane_i
),
timing as (
  select c.*,
         -- story for the demo: the GYD-FRA lane got worse in the last 2 weeks
         case when c.lane_i = 0 and c.ship_date >= date_trunc('week', current_date)::date - 14 and c.delay_r < 0.5 then 2
              when c.delay_r < 0.78 then 0
              when c.delay_r < 0.93 then 1
              else 3 end as delay_days
  from calc c
)
insert into shipments (awb, customer, origin, destination, ship_date, planned_arrival,
                       actual_arrival, weight_kg, cost_usd, status)
select '999-' || lpad((10000000 + t.g)::text, 8, '0'),
       t.customer, t.o, t.d, t.ship_date,
       t.ship_date + t.transit_days,
       case when t.ship_date + t.transit_days + t.delay_days <= current_date
            then t.ship_date + t.transit_days + t.delay_days end,
       t.weight_kg,
       round(t.weight_kg * (1.2 + 0.5 * t.transit_days) + 40, 2),
       case when t.ship_date + t.transit_days + t.delay_days <= current_date
            then 'delivered' else 'in_transit' end
from timing t;

-- KPIs per week (delivered shipments only for on-time and transit time)
create view weekly_kpi as
select date_trunc('week', ship_date)::date                                   as week_start,
       count(*)                                                              as shipments,
       round(100.0 * count(*) filter (where actual_arrival <= planned_arrival)
             / nullif(count(*) filter (where status = 'delivered'), 0), 1)  as on_time_pct,
       round(avg(actual_arrival - ship_date), 1)                             as avg_transit_days,
       round(sum(cost_usd) / sum(weight_kg), 2)                              as cost_per_kg
from shipments
group by 1;

-- KPIs per lane and week
create view lane_kpi as
select date_trunc('week', ship_date)::date as week_start,
       origin || '-' || destination        as lane,
       count(*)                            as shipments,
       round(100.0 * count(*) filter (where actual_arrival <= planned_arrival)
             / nullif(count(*) filter (where status = 'delivered'), 0), 1) as on_time_pct
from shipments
group by 1, 2;

select * from weekly_kpi order by week_start;
