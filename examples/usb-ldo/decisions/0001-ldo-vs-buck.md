---
id: 1
title: LDO instead of a buck converter
status: accepted
date: 2026-12-14
affects: [ldo]
---
# 0001 · LDO instead of a buck converter

## Context
150 mA at 3.3 V from 5 V. The ADC uses the rail as its reference (R3).

## Options
1. Buck: ~90 % efficient, switching ripple on the ADC reference.
2. LDO: 66 % at best, 0.26 W lost at 150 mA, quiet.

## Decision
LDO. 0.26 W is fine in this package and the rail stays clean.

## Consequences
Check the temperature rise; measure the rail noise (M1).
