def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    employee_model = env['hr.employee'].with_context(active_test=False)
    for employee in employee_model.search([]):
        values = {}
        if not employee.current_tor:
            previous = env['hr.appraisal'].search(
                [('employee_id', '=', employee.id), ('tor_old', '!=', False)],
                order='id desc', limit=1,
            )
            values['current_tor'] = previous.tor_old or employee_model._orbit_default_tor()
        if not employee.current_kpi:
            previous = env['hr.appraisal'].search(
                [('employee_id', '=', employee.id), ('kpi_old', '!=', False)],
                order='id desc', limit=1,
            )
            values['current_kpi'] = previous.kpi_old or employee_model._orbit_default_kpi()
        if values:
            employee.write(values)
