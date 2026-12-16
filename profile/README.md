<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./logo-dark.svg">
    <img alt="optimaru" src="./logo.svg" width="350">
  </picture>
</p>

<h1 align="center">Plan routes, shifts, and timetables</h1>

<p align="center">An open-source solver with ready-to-run Python models and a dependency-free, header-only C++ engine.</p>

<p align="center">
  <a href="https://github.com/optimaru/optimaru#quick-start"><strong>Quick start</strong></a> ·
  <a href="https://optimaru.com/engine-docs/latest/">Python docs</a> ·
  <a href="https://app.optimaru.com/demos/vehicle-routing/">Try the routing demo</a> ·
  <a href="https://optimaru.com">Website</a>
</p>

## Vehicle routing in action

<p align="center">
  <a href="https://github.com/optimaru/optimaru/blob/2293a3286069f67a1b2cfda128924aff7a10bc6b/examples/vehicle-routing.ipynb">
    <img src="https://raw.githubusercontent.com/optimaru/optimaru/2293a3286069f67a1b2cfda128924aff7a10bc6b/docs/assets/vehicle-routing-routes.png" alt="Five optimized truck routes connecting a depot to 50 customers in Seoul" width="590">
  </a>
  <br>
  <sub>Five trucks, 50 stops, four delivery windows, and a five-second solve budget.</sub>
</p>

## Explore the solver

| Use case | Example notebook |
| --- | --- |
| Routing | [Route deliveries with time windows](https://github.com/optimaru/optimaru/blob/main/examples/vehicle-routing.ipynb) |
| Scheduling | [Build a shift roster](https://github.com/optimaru/optimaru/blob/main/examples/employee-scheduling.ipynb) |
| Timetabling | [Schedule school lessons](https://github.com/optimaru/optimaru/blob/main/examples/school-timetabling.ipynb) |
| Packing | [Load a container in 3D](https://github.com/optimaru/optimaru/blob/main/examples/container-loading.ipynb) |

- [Browse all use cases](https://github.com/optimaru/optimaru#use-cases) to find a model and see which constraints it supports.
- [Reproduce the routing benchmarks](https://github.com/optimaru/optimaru/tree/main/benchmarks/vehicle-routing) on standard capacitated and time-window datasets.

Run the [Apache-2.0 solver locally](https://pypi.org/project/optimaru/) or use the
[hosted Enterprise API](https://github.com/optimaru/optimaru#solving-on-the-optimaru-api).
For questions and ideas, visit [Discussions](https://github.com/optimaru/optimaru/discussions).
