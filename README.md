# Event Registration and Check-in System

A menu-driven command-line application for managing events, registrations and attendance, built with Python and SQLite using only the standard library.

## Features
- Create, search, update and delete events
- Register and cancel participants, with capacity limits and duplicate prevention
- Check in participants and view attendance summaries
- Export attendee lists to CSV
- Back up and restore the database

## Run
    python -m src.main

## Test
    python -m unittest discover -s tests