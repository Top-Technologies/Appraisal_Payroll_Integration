import re
from lxml import html as lxml_html

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


# The supplied TOR document is the default role-document template requested
# for employees. The KPI section is kept separately for the KPI smart button.
_ORBIT_TOR_TEMPLATE = '''<h2><strong>Field Application Specialist Job Description</strong></h2>
<p><strong>About us:- Orbit Health Solutions PLC is a firm registered in Ethiopia and located in Addis Ababa. The company is engaged in trading of diversified product lines of Medical and pharmaceutical products as well as other business lines.</strong></p>
<h3><strong>Job Summary</strong></h3>
<p>A Life Sciences Field Application Specialist provides scientific and technical support to customers using life science products in the field, assisting with product installations, training, and troubleshooting. Act as a bridge between the company and its customers, ensuring product adoption and maximizing customer satisfaction</p>
<p>The Life Science Medical Equipment Application Specialist plays a pivotal role in bridging technical expertise with business development by driving the conversion of equipment sales into tailored service agreements. This role ensures customers maximize the value of their investments through proactive technical support, training, and strategic service solutions. The specialist will collaborate with sales and service teams to enhance customer retention, satisfaction, and recurring revenue.</p>
<h3><strong>Key Responsibilities:</strong></h3>
<h4><strong>Business Development Collaboration:</strong></h4>
<ul><li>Partner with the sales team to identify upsell/cross-sell opportunities during pre- and post-sale phases.</li>
<li>Train the sales team with equipment function, how it works and how it benefits the customer business and what are the basic differences from competitors products.</li>
<li>Provide post-sale technical assistance, including installation, troubleshooting, and software/hardware optimization.</li>
<li>Conduct on-site or virtual training to ensure proper equipment utilization.</li>
<li>Demonstrate ROI of service agreements through data-driven insights (e.g., reduced downtime, regulatory compliance).</li></ul>
<h4><strong>Service Agreement Conversion:</strong></h4>
<ul><li>Turn the identified equipment purchasers into long-term service contracts (preventive maintenance, calibration, repairs), you need to convert most of them in to service agreement with orbit. And you need to come with strategic plan and monthly, quarterly, biyearly and yearly targets.</li>
<li>Advices the management and the service team to Customize service agreements to align with customer operational needs, emphasizing cost efficiency, compliance, and minimized downtime.</li></ul>
<h4><strong>Technical &amp; Customer Support:</strong></h4>
<p>provide technical guidance to healthcare professionals, train on equipment usage, and offer solutions to address customer needs. You need also play a crucial role in understanding customer requirements and translating them into suitable product solutions. In order to be capable of giving technical supports for the customers you need to make your self up to date with the new technologies of Thermofisher scientific products and have better understanding on the competitors’ product. Always ready to give immediate solution for any application failure happen with in our machines.</p>
<h4><strong>Customer Relationship Management:</strong></h4>
<ul><li>Perform needs assessments to recommend service tiers (Basic, Premium, On-Demand).</li><li>Maintain strong post-sale relationships to foster loyalty and repeat business.</li></ul>
<h4><strong>Documentation &amp; Compliance:</strong></h4>
<ul><li>Prepare service proposals, contracts, and reports.</li><li>Ensure adherence to industry regulations (FDA, ISO, CE).</li><li>Kept both hard copy and electronics copies of contracts and services delivered to the customer.</li><li>Track every recodes of customers services given, maintenance done and any support given to the customer.</li><li>Make all documentations ready in case of auditing.</li></ul>
<h4><strong>Market Intelligence:</strong></h4>
<ul><li>Stay updated on industry trends and competitor service offerings to refine strategies.</li></ul>'''

_ORBIT_KPI_TEMPLATE = '''<h3><strong>Key Performance Indicators (KPIs) for your evaluation</strong></h3>
<ul><li>Service agreement conversion rate (equipment to contract).</li>
<li>Customer retention and satisfaction scores.</li>
<li>Generated revenue.</li>
<li>Level of client outreach throughout Ethiopia.</li></ul>'''

_PROPOSED_TOR_TEMPLATE = '''<h2><strong>Terms of Reference</strong></h2>
<h3><strong>Job Summary</strong></h3><p><br/></p>
<h3><strong>Key Responsibilities</strong></h3>
<h4><strong>Business Development Collaboration</strong></h4><p><br/></p>
<h4><strong>Service Agreement Conversion</strong></h4><p><br/></p>
<h4><strong>Technical &amp; Customer Support</strong></h4><p><br/></p>
<h4><strong>Customer Relationship Management</strong></h4><p><br/></p>
<h4><strong>Documentation &amp; Compliance</strong></h4><p><br/></p>
<h4><strong>Market Intelligence</strong></h4><p><br/></p>'''

_PROPOSED_KPI_TEMPLATE = '''<h3><strong>Key Performance Indicators (KPIs) for your evaluation</strong></h3>
<p><strong>Service agreement conversion rate:</strong></p><p><span style="font-weight: normal;">&#160;</span></p>
<p><strong>Customer retention and satisfaction:</strong></p><p><span style="font-weight: normal;">&#160;</span></p>
<p><strong>Generated revenue:</strong></p><p><span style="font-weight: normal;">&#160;</span></p>
<p><strong>Client outreach throughout Ethiopia:</strong></p><p><span style="font-weight: normal;">&#160;</span></p>'''

_APPRAISAL_BENEFIT_TYPES = (
    'Life Insurance', 'Medical Insurance', 'Housing', 'Vehicle', 'Commission', 'Other',
)


class HrAppraisalTrainingLine(models.Model):
    _name = 'hr.appraisal.training.line'
    _description = 'Appraisal Completed Training Line'

    appraisal_id = fields.Many2one('hr.appraisal', string='Appraisal', ondelete='cascade')
    training_name = fields.Char(string='Training / Certification Name', required=True)
    institution = fields.Char(string='Provider / Institution')
    completion_date = fields.Date(string='Completion Date')
    certificate_ref = fields.Char(string='Certificate Reference / Details')


class HrAppraisalTrainingGoalLine(models.Model):
    _name = 'hr.appraisal.training.goal.line'
    _description = 'Suggested Training Goal from Appraisal'
    _order = 'target_date, id'

    appraisal_id = fields.Many2one('hr.appraisal', required=True, ondelete='cascade', index=True)
    training_name = fields.Char(string='Suggested Training', required=True)
    description = fields.Text(string='Purpose / Expected Outcome')
    target_date = fields.Date(string='Target Date')
    goal_id = fields.Many2one('hr.appraisal.goal', string='Linked Goal', readonly=True, copy=False, ondelete='set null')
    goal_progression = fields.Selection(related='goal_id.progression', string='Goal Progress', readonly=True)


class HrAppraisalBenefitLine(models.Model):
    _name = 'hr.appraisal.benefit.line'
    _description = 'Appraisal Benefit Summary Line'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    appraisal_id = fields.Many2one('hr.appraisal', required=True, ondelete='cascade', index=True)
    benefit_name = fields.Char(required=True)
    description = fields.Text()
    annual_company_cost = fields.Monetary(currency_field='currency_id')
    annual_employee_benefit = fields.Monetary(currency_field='currency_id')
    annual_employee_benefit_expression = fields.Char(
        string='Annual Employee Benefit',
        help='Enter one amount or add amounts with +, for example 30000+30000+30000.',
    )
    currency_id = fields.Many2one(related='appraisal_id.currency_id', readonly=True)

    @api.model
    def _sum_benefit_expression(self, expression):
        expression = (expression or '').replace(',', '').replace(' ', '')
        if not expression:
            return 0.0
        parts = expression.split('+')
        if any(not re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)', part) for part in parts):
            raise ValidationError(_("Enter amounts as numbers separated by '+', for example 30000+30000."))
        return sum(float(part) for part in parts)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'annual_employee_benefit_expression' in vals:
                vals['annual_employee_benefit'] = self._sum_benefit_expression(
                    vals['annual_employee_benefit_expression']
                )
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if 'annual_employee_benefit_expression' in vals:
            vals['annual_employee_benefit'] = self._sum_benefit_expression(
                vals['annual_employee_benefit_expression']
            )
        return super().write(vals)

    @api.onchange('annual_employee_benefit_expression')
    def _onchange_annual_employee_benefit_expression(self):
        for line in self:
            line.annual_employee_benefit = self._sum_benefit_expression(
                line.annual_employee_benefit_expression
            )


class HrAppraisalEmployeeDocument(models.TransientModel):
    _name = 'hr.appraisal.employee.document'
    _description = 'Employee Current TOR or KPI'

    employee_id = fields.Many2one('hr.employee', required=True, readonly=True)
    document_type = fields.Selection([('tor', 'Current TOR'), ('kpi', 'Current KPI')], required=True, readonly=True)
    document_html = fields.Html(compute='_compute_document_html', inverse='_inverse_document_html', readonly=False)

    def action_save_document(self):
        self.ensure_one()
        if self.employee_id:
            field_name = 'current_tor' if self.document_type == 'tor' else 'current_kpi'
            self.employee_id.write({field_name: self.document_html or False})
        return {'type': 'ir.actions.act_window_close'}

    @api.depends('employee_id', 'document_type')
    def _compute_document_html(self):
        for wizard in self:
            wizard.document_html = wizard.employee_id.current_tor if wizard.document_type == 'tor' else wizard.employee_id.current_kpi

    def _inverse_document_html(self):
        for wizard in self:
            if wizard.employee_id:
                wizard.employee_id.write({'current_tor' if wizard.document_type == 'tor' else 'current_kpi': wizard.document_html})


class HrEmployeeRoleDocumentHistory(models.Model):
    _name = 'hr.employee.role.document.history'
    _description = 'Employee TOR and KPI History'
    _order = 'effective_date desc, id desc'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')
    appraisal_id = fields.Many2one('hr.appraisal', readonly=True, ondelete='set null')
    effective_date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    tor = fields.Html(string='Terms of Reference')
    kpi = fields.Html(string='Key Performance Indicators')


class HrResumeLineCertificatePreview(models.Model):
    _inherit = 'hr.resume.line'

    def action_preview_certificate(self):
        self.ensure_one()
        if not self.certificate_file:
            return False
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/hr.resume.line/{self.id}/certificate_file?download=false',
            'target': 'new',
        }


class ApprovalRequestPerDiem(models.Model):
    _inherit = 'approval.request'

    is_per_diem_request = fields.Boolean(
        compute='_compute_is_per_diem_request',
    )
    perdiem_employee_id = fields.Many2one(
        'hr.employee', string='Employee', default=lambda self: self._default_perdiem_employee(),
        check_company=True, tracking=True,
    )
    place_visited = fields.Char(string='Place Visited', tracking=True)
    accounting_year_end = fields.Char(string='Accounting Year End', size=4, tracking=True)
    departure_date = fields.Date(string='Date of Departure', tracking=True)
    return_date = fields.Date(string='Date Returned', tracking=True)

    perdiem_currency_id = fields.Many2one(
        'res.currency', string='Currency', default=lambda self: self.env.company.currency_id,
        tracking=True,
    )
    perdiem_days = fields.Float(string='Number of Days', compute='_compute_perdiem_days', store=True, tracking=True)
    perdiem_per_day = fields.Monetary(
        string='Per Diem per Day', currency_field='perdiem_currency_id', tracking=True,
    )
    perdiem_total = fields.Monetary(
        string='Total Per Diem Amount', currency_field='perdiem_currency_id',
        compute='_compute_perdiem_total', store=True, tracking=True,
    )

    advance_company_amount = fields.Monetary(
        string='Advance Taken from Company', currency_field='perdiem_currency_id', tracking=True,
    )
    advance_company_amount_2 = fields.Monetary(
        string='Additional Company Advance', currency_field='perdiem_currency_id', tracking=True,
    )
    advance_other_amount = fields.Monetary(
        string='Advance from Other Sources', currency_field='perdiem_currency_id', tracking=True,
    )

    hotel_amount = fields.Monetary(
        string='Hotel Room Consumption', currency_field='perdiem_currency_id', tracking=True,
    )
    additional_payment_amount = fields.Monetary(
        string='Additional Payment', currency_field='perdiem_currency_id', tracking=True,
    )
    travel_ticket_amount = fields.Monetary(
        string='Air / Bus / Train Ticket', currency_field='perdiem_currency_id', tracking=True,
    )

    # The settlement totals remain editable as in the supplied form. A single
    # currency is selected per request and is shared by every monetary field.
    total_perdiem_travel = fields.Monetary(
        string='Total Per Diem and Traveling', currency_field='perdiem_currency_id', tracking=True,
        compute='_compute_perdiem_settlement_totals', store=True,
    )
    total_recoverable_travel = fields.Monetary(
        string='Total Recoverable Traveling Expenses', currency_field='perdiem_currency_id', tracking=True,
        compute='_compute_perdiem_settlement_totals', store=True,
    )
    balance_due_orbit = fields.Monetary(
        string='Balance Due to ORBIT', currency_field='perdiem_currency_id', tracking=True,
        compute='_compute_perdiem_settlement_totals', store=True,
    )
    employee_acknowledgement = fields.Boolean(string='Employee Acknowledgement', tracking=True)

    @api.model
    def _default_perdiem_employee(self):
        return self.env['hr.employee'].search([
            ('user_id', '=', self.env.user.id),
            ('company_id', '=', self.env.company.id),
        ], limit=1)

    @api.depends('category_id')
    def _compute_is_per_diem_request(self):
        category = self.env.ref(
            'appraisal_payroll_integration.approval_category_per_diem',
            raise_if_not_found=False,
        )
        for request in self:
            request.is_per_diem_request = bool(
                request.category_id
                and (
                    request.category_id == category
                    or (request.category_id.name or '').strip().casefold() == 'per diem request'
                )
            )

    @api.depends('perdiem_days', 'perdiem_per_day')
    def _compute_perdiem_total(self):
        for request in self:
            request.perdiem_total = request.perdiem_days * request.perdiem_per_day

    @api.depends('departure_date', 'return_date')
    def _compute_perdiem_days(self):
        for request in self:
            request.perdiem_days = (
                (request.return_date - request.departure_date).days
                if request.departure_date and request.return_date else 0.0
            )

    @api.depends(
        'perdiem_total', 'hotel_amount', 'additional_payment_amount',
        'travel_ticket_amount', 'advance_company_amount', 'advance_company_amount_2',
    )
    def _compute_perdiem_settlement_totals(self):
        for request in self:
            total = request.perdiem_total + request.hotel_amount + request.additional_payment_amount
            request.total_perdiem_travel = total
            request.total_recoverable_travel = total + request.travel_ticket_amount
            request.balance_due_orbit = request.advance_company_amount + request.advance_company_amount_2 - total

    @api.onchange('request_owner_id')
    def _onchange_perdiem_request_owner(self):
        if self.request_owner_id:
            employee = self.env['hr.employee'].search([
                ('user_id', '=', self.request_owner_id.id),
                ('company_id', '=', self.company_id.id),
            ], limit=1)
            if employee:
                self.perdiem_employee_id = employee

    @api.constrains('departure_date', 'return_date')
    def _check_perdiem_dates(self):
        for request in self:
            if request.departure_date and request.return_date and request.departure_date > request.return_date:
                raise ValidationError(_('The departure date must be on or before the return date.'))

    @api.constrains('accounting_year_end')
    def _check_accounting_year_end(self):
        for request in self:
            if request.accounting_year_end and not re.fullmatch(r'\d{4}', request.accounting_year_end):
                raise ValidationError(_('Accounting Year End must be a four-digit year, such as 2026.'))


class HrAppraisalGoal(models.Model):
    _inherit = 'hr.appraisal.goal'

    source_appraisal_id = fields.Many2one(
        'hr.appraisal', string='Source Appraisal', readonly=True, copy=False, ondelete='set null'
    )


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    guarantor = fields.Char(string='Guarantor', groups='hr.group_hr_user', tracking=True)
    guarantor_phone = fields.Char(string='Guarantor Phone', groups='hr.group_hr_user', tracking=True)
    current_tor = fields.Html(
        string='Current Terms of Reference', groups='hr.group_hr_user',
        default=lambda self: self._orbit_default_tor(),
    )
    current_kpi = fields.Html(
        string='Current Key Performance Indicators', groups='hr.group_hr_user',
        default=lambda self: self._orbit_default_kpi(),
    )

    @api.model
    def _orbit_default_tor(self):
        return _ORBIT_TOR_TEMPLATE

    @api.model
    def _orbit_default_kpi(self):
        return _ORBIT_KPI_TEMPLATE

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('current_tor', self._orbit_default_tor())
            vals.setdefault('current_kpi', self._orbit_default_kpi())
        return super().create(vals_list)


class HrAppraisal(models.Model):
    _inherit = 'hr.appraisal'

    _RATING_CRITERIA = {
        'planningexecution': 'planning',
        'reportingdocumentation': 'reporting',
        'timelydelivery': 'delivery',
        'problemsolvingskill': 'problem_solving',
        'jobknowledge': 'knowledge',
        'qualityofwork': 'quality',
        'attendancepunctuality': 'attendance',
        'initiativeownership': 'initiative',
        'communicationteamworkcollaboration': 'communication',
        'dependabilityaccountability': 'dependability',
    }

    # --- REQUIREMENTS 1 & 2: PAYROLL & EMPLOYMENT INTEGRATION ---
    employment_start_date = fields.Date(string='Employment Start Date', compute='_compute_current_payroll_data', readonly=True, compute_sudo=True, store=True)

    # Current Pay & Allowances (Read-only from Payslip / Contract)
    basic_salary_kp = fields.Monetary(string='Basic Salary', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    fuel_allowance_kp = fields.Monetary(string='Fuel Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    house_allowance_kp = fields.Monetary(string='House Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    mobile_allowance_kp = fields.Monetary(string='Mobile Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    position_allowance_kp = fields.Monetary(string='Position Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    taxable_transport_allowance_kp = fields.Monetary(string='Taxable Transport Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    non_taxable_transport_allowance_kp = fields.Monetary(string='Non-Taxable Transport Allowance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)

    # Totals & Deductions (Read-only)
    gross_salary_kp = fields.Monetary(
        string='Gross Salary', currency_field='currency_id',
        compute='_compute_employee_gross_salary', compute_sudo=True, readonly=True,
    )
    taxable_salary_kp = fields.Monetary(string='Taxable Salary', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    income_tax_kp = fields.Monetary(string='Income Tax', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    loan_advance_kp = fields.Monetary(string='Loan Advance', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    employee_pension_7_kp = fields.Monetary(string='Employee Pension 7%', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    employee_pension_11_kp = fields.Monetary(string='Employee Pension 11%', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)
    net_salary_kp = fields.Monetary(string='Net Salary', currency_field='currency_id', readonly=True, compute="_compute_current_payroll_data", compute_sudo=True, store=True)

    # Proposed / Adjusted Compensation Fields (Editable during Appraisal)
    proposed_job_id = fields.Many2one('hr.job', string='Proposed Position / Job')
    proposed_basic_salary_kp = fields.Monetary(string='Proposed Basic Salary', currency_field='currency_id')
    proposed_gross_salary_kp = fields.Monetary(string='Proposed Gross Salary', currency_field='currency_id')
    proposed_fuel_allowance_kp = fields.Monetary(string='Proposed Fuel Allowance', currency_field='currency_id')
    proposed_house_allowance_kp = fields.Monetary(string='Proposed House Allowance', currency_field='currency_id')
    proposed_mobile_allowance_kp = fields.Monetary(string='Proposed Mobile Allowance', currency_field='currency_id')
    proposed_position_allowance_kp = fields.Monetary(string='Proposed Position Allowance', currency_field='currency_id')
    proposed_taxable_transport_allowance_kp = fields.Monetary(string='Proposed Taxable Transport Allowance', currency_field='currency_id')
    proposed_non_taxable_transport_allowance_kp = fields.Monetary(string='Proposed Non-Taxable Transport Allowance', currency_field='currency_id')
    proposed_net_salary_kp = fields.Monetary(string='Proposed Net Salary', currency_field='currency_id')

    # Structured scores embedded in the appraisal's self and manager review forms.
    self_rating_planning = fields.Float(string='Planning & Execution', digits=(16, 2))
    self_rating_reporting = fields.Float(string='Reporting & Documentation', digits=(16, 2))
    self_rating_delivery = fields.Float(string='Timely Delivery', digits=(16, 2))
    self_rating_problem_solving = fields.Float(string='Problem-Solving Skill', digits=(16, 2))
    self_rating_knowledge = fields.Float(string='Job Knowledge', digits=(16, 2))
    self_rating_quality = fields.Float(string='Quality of Work', digits=(16, 2))
    self_rating_attendance = fields.Float(string='Attendance & Punctuality', digits=(16, 2))
    self_rating_initiative = fields.Float(string='Initiative & Ownership', digits=(16, 2))
    self_rating_communication = fields.Float(string='Communication, Teamwork & Collaboration', digits=(16, 2))
    self_rating_dependability = fields.Float(string='Dependability & Accountability', digits=(16, 2))

    mgr_rating_planning = fields.Float(string='Planning & Execution', digits=(16, 2))
    mgr_rating_reporting = fields.Float(string='Reporting & Documentation', digits=(16, 2))
    mgr_rating_delivery = fields.Float(string='Timely Delivery', digits=(16, 2))
    mgr_rating_problem_solving = fields.Float(string='Problem-Solving Skill', digits=(16, 2))
    mgr_rating_knowledge = fields.Float(string='Job Knowledge', digits=(16, 2))
    mgr_rating_quality = fields.Float(string='Quality of Work', digits=(16, 2))
    mgr_rating_attendance = fields.Float(string='Attendance & Punctuality', digits=(16, 2))
    mgr_rating_initiative = fields.Float(string='Initiative & Ownership', digits=(16, 2))
    mgr_rating_communication = fields.Float(string='Communication, Teamwork & Collaboration', digits=(16, 2))
    mgr_rating_dependability = fields.Float(string='Dependability & Accountability', digits=(16, 2))

    company_logo = fields.Image(related='company_id.logo', readonly=True)
    employee_badge_id = fields.Char(related='employee_id.barcode', readonly=True, groups='hr.group_hr_user')
    manager_name_display = fields.Char(
        string='Manager / Reviewer',
        compute='_compute_manager_name_display',
    )
    uses_orbit_html_template = fields.Boolean(
        string='Uses Orbit HTML Appraisal',
        compute='_compute_uses_orbit_html_template',
    )
    has_external_appraisal_pdf = fields.Boolean(
        string='External Appraisal PDF Available',
        compute='_compute_has_external_appraisal_pdf',
    )
    review_period_start = fields.Date(string='Review Period Start')
    review_period_end = fields.Date(string='Review Period End')
    review_date = fields.Date(string='Review Date', default=fields.Date.context_today)

    self_evidence_planning = fields.Text(string='Self Evidence: Planning & Execution')
    self_evidence_reporting = fields.Text(string='Self Evidence: Reporting & Documentation')
    self_evidence_delivery = fields.Text(string='Self Evidence: Timely Delivery')
    self_evidence_problem_solving = fields.Text(string='Self Evidence: Problem-Solving Skill')
    self_evidence_knowledge = fields.Text(string='Self Evidence: Job Knowledge')
    self_evidence_quality = fields.Text(string='Self Evidence: Quality of Work')
    self_evidence_attendance = fields.Text(string='Self Evidence: Attendance & Punctuality')
    self_evidence_initiative = fields.Text(string='Self Evidence: Initiative & Ownership')
    self_evidence_communication = fields.Text(string='Self Evidence: Communication, Teamwork & Collaboration')
    self_evidence_dependability = fields.Text(string='Self Evidence: Dependability & Accountability')

    mgr_evidence_planning = fields.Text(string='Manager Evidence: Planning & Execution')
    mgr_evidence_reporting = fields.Text(string='Manager Evidence: Reporting & Documentation')
    mgr_evidence_delivery = fields.Text(string='Manager Evidence: Timely Delivery')
    mgr_evidence_problem_solving = fields.Text(string='Manager Evidence: Problem-Solving Skill')
    mgr_evidence_knowledge = fields.Text(string='Manager Evidence: Job Knowledge')
    mgr_evidence_quality = fields.Text(string='Manager Evidence: Quality of Work')
    mgr_evidence_attendance = fields.Text(string='Manager Evidence: Attendance & Punctuality')
    mgr_evidence_initiative = fields.Text(string='Manager Evidence: Initiative & Ownership')
    mgr_evidence_communication = fields.Text(string='Manager Evidence: Communication, Teamwork & Collaboration')
    mgr_evidence_dependability = fields.Text(string='Manager Evidence: Dependability & Accountability')

    self_overall_rating = fields.Float(string='Self Overall Performance Rating', digits=(16, 2))
    mgr_overall_rating = fields.Float(string='Manager Overall Performance Rating', digits=(16, 2))

    self_result_goals = fields.Text(string='Self Review: Goals and Deliverables')
    self_proud_accomplishment = fields.Text(string='Self Review: Proud Accomplishment')
    self_unmet_goals = fields.Text(string='Self Review: Unmet Goals and Lessons')
    self_strengths = fields.Text(string='Self Review: Strengths')
    self_development_areas = fields.Text(string='Self Review: Development Areas')
    self_support_needed = fields.Text(string='Self Review: Support Needed')
    self_teamwork = fields.Text(string='Self Review: Teamwork and Stakeholders')
    self_role_effectiveness = fields.Text(string='Self Review: Role Effectiveness')
    self_culture = fields.Text(string='Self Review: Organizational Culture')
    self_additional_comments = fields.Text(string='Self Review: Additional Comments')
    self_signature = fields.Char(string='Employee Signature / Name')
    self_signature_date = fields.Date(string='Employee Signature Date')
    reviewer_signature = fields.Char(string='Reviewer Signature / Name')

    mgr_evaluation_summary = fields.Text(string='Manager Evaluation')
    mgr_additional_comments = fields.Text(string='Manager Additional Comments')
    mgr_agreed_goals = fields.Text(string='Goals Agreed by Employee and Manager')
    mgr_employee_signature = fields.Char(string='Employee Signature / Name')
    mgr_employee_signature_date = fields.Date(string='Employee Signature Date')
    mgr_signature = fields.Char(string='Manager Signature / Name')
    mgr_signature_date = fields.Date(string='Manager Signature Date')
    review_verified = fields.Boolean(string='Review Discussed with Employee')

    @api.depends('manager_ids', 'manager_ids.name')
    def _compute_manager_name_display(self):
        for appraisal in self:
            appraisal.manager_name_display = ', '.join(appraisal.manager_ids.mapped('name'))

    @api.depends('appraisal_template_id', 'appraisal_template_id.description')
    def _compute_uses_orbit_html_template(self):
        for appraisal in self:
            appraisal.uses_orbit_html_template = bool(
                appraisal.appraisal_template_id
                and (appraisal.appraisal_template_id.description or '').strip().casefold()
                == 'orbit appraisal'
            )

    @api.depends_context('uid')
    def _compute_has_external_appraisal_pdf(self):
        installed = bool(self.env['ir.module.module'].sudo().search_count([
            ('name', '=', 'hr_appraisal_pdf'),
            ('state', '=', 'installed'),
        ]))
        for appraisal in self:
            appraisal.has_external_appraisal_pdf = installed

    # Additional benefits and role documents captured during the appraisal.
    benefit_life_insurance = fields.Text(string='Life Insurance', groups='hr.group_hr_user')
    benefit_medical_insurance = fields.Text(string='Medical Insurance', groups='hr.group_hr_user')
    benefit_housing = fields.Text(string='Housing', groups='hr.group_hr_user')
    benefit_vehicle = fields.Text(string='Vehicle', groups='hr.group_hr_user')
    benefit_commission = fields.Text(string='Commission', groups='hr.group_hr_user')
    benefit_other = fields.Text(string='Other Benefits', groups='hr.group_hr_user')
    benefit_life_insurance_monthly = fields.Monetary(string='Life Insurance Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_life_insurance_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')
    benefit_medical_insurance_monthly = fields.Monetary(string='Medical Insurance Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_medical_insurance_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')
    benefit_housing_monthly = fields.Monetary(string='Housing Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_housing_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')
    benefit_vehicle_monthly = fields.Monetary(string='Vehicle Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_vehicle_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')
    benefit_commission_monthly = fields.Monetary(string='Commission Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_commission_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')
    benefit_other_monthly = fields.Monetary(string='Other Benefit Monthly Amount', currency_field='currency_id', groups='hr.group_hr_user')
    benefit_other_annual = fields.Monetary(compute='_compute_annual_benefits', store=True, currency_field='currency_id', groups='hr.group_hr_user')

    @api.depends('benefit_life_insurance_monthly', 'benefit_medical_insurance_monthly', 'benefit_housing_monthly', 'benefit_vehicle_monthly', 'benefit_commission_monthly', 'benefit_other_monthly')
    def _compute_annual_benefits(self):
        for appraisal in self:
            for name in ('life_insurance', 'medical_insurance', 'housing', 'vehicle', 'commission', 'other'):
                appraisal[f'benefit_{name}_annual'] = appraisal[f'benefit_{name}_monthly'] * 12

    tor_old = fields.Html(string='Current TOR', groups='hr.group_hr_user')
    tor_new = fields.Html(string='Proposed TOR', groups='hr.group_hr_user', default=lambda self: _PROPOSED_TOR_TEMPLATE)
    kpi_old = fields.Html(string='Current KPI', groups='hr.group_hr_user')
    kpi_new = fields.Html(string='Proposed KPI', groups='hr.group_hr_user', default=lambda self: _PROPOSED_KPI_TEMPLATE)

    bank_information = fields.Text(string='Bank Information', groups='hr.group_hr_user')
    guarantor_information = fields.Text(string='Guarantor', groups='hr.group_hr_user')
    emergency_contact_information = fields.Text(string='Emergency Contact', groups='hr.group_hr_user')

    employee_current_tor_count = fields.Integer(compute='_compute_employee_current_document_counts', compute_sudo=True)
    employee_current_kpi_count = fields.Integer(compute='_compute_employee_current_document_counts', compute_sudo=True)
    employee_current_tor = fields.Html(related='employee_id.current_tor', readonly=True, groups='hr.group_hr_user')
    employee_current_kpi = fields.Html(related='employee_id.current_kpi', readonly=True, groups='hr.group_hr_user')
    employee_bank_account_ids = fields.Many2many(related='employee_id.bank_account_ids', readonly=True, groups='hr.group_hr_user')
    employee_emergency_contact = fields.Char(related='employee_id.emergency_contact', readonly=True, groups='hr.group_hr_user')
    employee_emergency_phone = fields.Char(related='employee_id.emergency_phone', readonly=True, groups='hr.group_hr_user')
    employee_guarantor = fields.Char(related='employee_id.guarantor', readonly=True, groups='hr.group_hr_user')
    employee_guarantor_phone = fields.Char(related='employee_id.guarantor_phone', readonly=True, groups='hr.group_hr_user')

    benefit_line_ids = fields.One2many(
        'hr.appraisal.benefit.line', 'appraisal_id', string='Annual Benefits',
    )
    total_annual_company_benefit_cost = fields.Monetary(
        string='Total Annual Company Cost', currency_field='currency_id',
        compute='_compute_annual_benefit_totals', store=True, groups='hr.group_hr_user',
    )
    total_annual_employee_benefit = fields.Monetary(
        string='Total Annual Employee Benefit', currency_field='currency_id',
        compute='_compute_annual_benefit_totals', store=True, groups='hr.group_hr_user',
    )

    @api.depends('benefit_line_ids.annual_company_cost', 'benefit_line_ids.annual_employee_benefit')
    def _compute_annual_benefit_totals(self):
        for appraisal in self:
            appraisal.total_annual_company_benefit_cost = sum(appraisal.benefit_line_ids.mapped('annual_company_cost'))
            appraisal.total_annual_employee_benefit = sum(appraisal.benefit_line_ids.mapped('annual_employee_benefit'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('benefit_line_ids'):
                vals['benefit_line_ids'] = [
                    (0, 0, {'sequence': index * 10, 'benefit_name': name})
                    for index, name in enumerate(_APPRAISAL_BENEFIT_TYPES, 1)
                ]
        return super().create(vals_list)

    @api.model
    def _initialize_standard_benefit_lines(self):
        """Add missing standard benefit rows to appraisals already in the database."""
        appraisals = self.sudo().search([])
        for appraisal in appraisals:
            for line in appraisal.benefit_line_ids.filtered(
                lambda item: not item.annual_employee_benefit_expression and item.annual_employee_benefit
            ):
                line.annual_employee_benefit_expression = f'{line.annual_employee_benefit:g}'
            existing_names = set(appraisal.benefit_line_ids.mapped('benefit_name'))
            empty_lines = appraisal.benefit_line_ids.filtered(lambda line: not line.benefit_name)
            missing_names = [name for name in _APPRAISAL_BENEFIT_TYPES if name not in existing_names]
            for name in missing_names:
                if empty_lines:
                    line = empty_lines[0]
                    empty_lines -= line
                    line.benefit_name = name
                else:
                    self.env['hr.appraisal.benefit.line'].sudo().create({
                        'appraisal_id': appraisal.id,
                        'sequence': (_APPRAISAL_BENEFIT_TYPES.index(name) + 1) * 10,
                        'benefit_name': name,
                    })

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='employee_id.company_id.currency_id',
        readonly=True
    )

    @api.depends('employee_id', 'employee_id.current_tor', 'employee_id.current_kpi')
    def _compute_employee_current_document_counts(self):
        for appraisal in self:
            appraisal.employee_current_tor_count = int(bool(appraisal.employee_id.current_tor))
            appraisal.employee_current_kpi_count = int(bool(appraisal.employee_id.current_kpi))

    @api.depends('employee_id')
    def _compute_employee_gross_salary(self):
        for appraisal in self:
            employee = appraisal.employee_id.sudo()
            appraisal.gross_salary_kp = (
                employee['x_studio_gross_salary']
                if employee and 'x_studio_gross_salary' in employee._fields
                else 0.0
            )

    def _open_employee_current_document(self, document_type, title):
        self.ensure_one()
        if not self.employee_id:
            return False
        wizard = self.env['hr.appraisal.employee.document'].create({
            'employee_id': self.employee_id.id,
            'document_type': document_type,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': title,
            'res_model': 'hr.appraisal.employee.document',
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_open_current_tor(self):
        return self._open_employee_current_document(
            'tor', _('Current TOR')
        )

    def action_open_current_kpi(self):
        return self._open_employee_current_document(
            'kpi', _('Current KPI')
        )

    self_overall_performance = fields.Float(
        string="Self Overall Performance",
        compute="_compute_self_overall_performance",
        store=True,
        readonly=True
    )

    mgr_overall_performance = fields.Float(
        string="Manager Overall Performance",
        compute="_compute_mgr_overall_performance",
        store=True,
        readonly=True
    )

    @api.constrains(
        'self_rating_planning', 'self_rating_reporting', 'self_rating_delivery',
        'self_rating_problem_solving', 'self_rating_knowledge', 'self_rating_quality',
        'self_rating_attendance', 'self_rating_initiative', 'self_rating_communication',
        'self_rating_dependability', 'mgr_rating_planning', 'mgr_rating_reporting',
        'mgr_rating_delivery', 'mgr_rating_problem_solving', 'mgr_rating_knowledge',
        'mgr_rating_quality', 'mgr_rating_attendance', 'mgr_rating_initiative',
        'mgr_rating_communication', 'mgr_rating_dependability',
        'self_overall_rating', 'mgr_overall_rating',
    )
    def _check_structured_appraisal_ratings(self):
        for appraisal in self:
            for field_name in self._structured_rating_fields() + ('self_overall_rating', 'mgr_overall_rating'):
                score = appraisal[field_name]
                if score and not 1 <= score <= 5:
                    raise ValidationError(_('Performance ratings must be between 1 and 5.'))

    @api.model
    def _structured_rating_fields(self):
        return (
            'self_rating_planning', 'self_rating_reporting', 'self_rating_delivery',
            'self_rating_problem_solving', 'self_rating_knowledge', 'self_rating_quality',
            'self_rating_attendance', 'self_rating_initiative', 'self_rating_communication',
            'self_rating_dependability', 'mgr_rating_planning', 'mgr_rating_reporting',
            'mgr_rating_delivery', 'mgr_rating_problem_solving', 'mgr_rating_knowledge',
            'mgr_rating_quality', 'mgr_rating_attendance', 'mgr_rating_initiative',
            'mgr_rating_communication', 'mgr_rating_dependability',
        )

    # --- REQUIREMENT 7: EMPLOYEE TRAINING ATTENDANCE ---
    training_attendance_ids = fields.Many2many(
        'hr.resume.line',
        string='Training Attendances',
        compute='_compute_training_attendance_ids',
        compute_sudo=True,
    )

    employee_equipment_count = fields.Integer(
        string='Equipment',
        compute='_compute_employee_equipment_count',
        compute_sudo=True,
    )

    suggested_training_goal_ids = fields.One2many(
        'hr.appraisal.training.goal.line', 'appraisal_id', string='Suggested Training Goals'
    )

    # Kept for compatibility with existing appraisal training entries.
    # Legacy manual appraisal lines are retained for existing data only.
    training_line_ids = fields.One2many(
        'hr.appraisal.training.line',
        'appraisal_id',
        string='Trainings Taken During Year'
    )
    total_trainings_taken = fields.Integer(
        string='Total Trainings Taken',
        compute='_compute_total_trainings',
        store=True,
        readonly=True
    )

    @api.depends('employee_id', 'employee_id.resume_line_ids', 'employee_id.resume_line_ids.is_course')
    def _compute_training_attendance_ids(self):
        for record in self:
            record.training_attendance_ids = record.employee_id.resume_line_ids.filtered('is_course')

    @api.depends('employee_id', 'employee_id.equipment_ids', 'employee_id.equipment_ids.name')
    def _compute_employee_equipment_count(self):
        for record in self:
            equipment = record.employee_id.sudo().equipment_ids
            record.employee_equipment_count = len(equipment)

    def action_open_employee_equipment(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Employee Equipment'),
            'res_model': 'maintenance.equipment',
            'view_mode': 'list,form',
            'domain': [('employee_id', '=', self.employee_id.id)],
            'context': {'default_employee_id': self.employee_id.id},
        }

    @api.depends('training_attendance_ids')
    def _compute_total_trainings(self):
        for record in self:
            record.total_trainings_taken = len(record.training_attendance_ids)

    def action_done(self):
        result = super().action_done()
        completed = self.filtered(lambda appraisal: appraisal.state == '3_done')
        completed._sync_suggested_training_goals()
        for appraisal in completed:
            appraisal._apply_approved_payroll()
        return result

    def _apply_approved_payroll(self):
        for appraisal in self:
            employee = appraisal.employee_id.sudo()
            version = employee.current_version_id
            if version and appraisal.proposed_basic_salary_kp > 0:
                version.sudo().write({'wage': appraisal.proposed_basic_salary_kp})
            if appraisal.proposed_gross_salary_kp > 0 and 'x_studio_gross_salary' in employee._fields:
                employee.write({'x_studio_gross_salary': appraisal.proposed_gross_salary_kp})
            elif appraisal.proposed_gross_salary_kp > 0:
                employee.message_post(body=_(
                    "Proposed gross salary was not applied because the employee field "
                    "x_studio_gross_salary is not installed in this database."
                ))
            if appraisal.tor_new:
                employee.write({'current_tor': appraisal.tor_new})
            if appraisal.kpi_new:
                employee.write({'current_kpi': appraisal.kpi_new})
            if appraisal.tor_new or appraisal.kpi_new:
                self.env['hr.employee.role.document.history'].sudo().create({
                    'employee_id': employee.id,
                    'appraisal_id': appraisal.id,
                    'effective_date': appraisal.review_date or fields.Date.context_today(self),
                    'tor': appraisal.tor_new or employee.current_tor,
                    'kpi': appraisal.kpi_new or employee.current_kpi,
                })

    def action_apply_approved_payroll(self):
        self.ensure_one()
        self._apply_approved_payroll()
        return True

    def _generate_appraisal_pdf_attachment(self):
        """Render this appraisal as a PDF and attach it to the appraisal."""
        self.ensure_one()
        report = self._get_appraisal_pdf_report()
        pdf_content, _ = report._render_qweb_pdf(report, res_ids=[self.id])
        employee_name = (self.employee_id.name or 'Employee').replace(' ', '_')
        return self.env['ir.attachment'].create({
            'name': f'Appraisal_{employee_name}_{self.id}.pdf',
            'type': 'binary',
            'raw': pdf_content,
            'res_model': 'hr.appraisal',
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })

    def action_print_appraisal_pdf(self):
        self.ensure_one()
        return self._get_appraisal_pdf_report().report_action(self)

    def _get_appraisal_pdf_report(self):
        """Find this module's report IDs using the technical name active in this database."""
        model_data = self.env['ir.model.data'].sudo()
        module_name = __package__.split('.')[-2]
        template_xmlid = model_data.search([
            ('module', '=', module_name),
            ('name', '=', 'report_appraisal_document'),
            ('model', '=', 'ir.ui.view'),
        ], limit=1)
        if not template_xmlid:
            raise ValueError("The appraisal PDF template is not installed.")

        action_xmlid = model_data.search([
            ('module', '=', template_xmlid.module),
            ('name', '=', 'action_report_hr_appraisal'),
            ('model', '=', 'ir.actions.report'),
        ], limit=1)
        if not action_xmlid:
            raise ValueError("The appraisal PDF report action is not installed.")

        report = self.env['ir.actions.report'].browse(action_xmlid.res_id)
        report_name = f'{template_xmlid.module}.{template_xmlid.name}'
        if report.report_name != report_name or report.report_file != report_name:
            report.sudo().write({'report_name': report_name, 'report_file': report_name})
        return report

    @api.model
    def _configure_appraisal_print_reports(self):
        """Keep one appraisal Print-menu action and use the full custom appraisal form."""
        module_name = __package__.split('.')[-2]
        report_name = f'{module_name}.report_appraisal_document'
        local_report = self.env.ref(
            f'{module_name}.action_report_hr_appraisal', raise_if_not_found=False
        )

        canonical_report = self.env.ref(
            'hr_appraisal_pdf.action_report_hr_appraisal', raise_if_not_found=False
        )
        if canonical_report and canonical_report.model == 'hr.appraisal':
            canonical_report.write({
                'name': 'Appraisal PDF',
                'report_name': report_name,
                'report_file': report_name,
            })
            if not canonical_report.binding_model_id:
                canonical_report.write({
                    'binding_model_id': self.env.ref('hr_appraisal.model_hr_appraisal').id,
                    'binding_type': 'report',
                })
            if local_report:
                local_report.unlink_action()
        elif local_report:
            local_report.write({
                'name': 'Appraisal PDF',
                'report_name': report_name,
                'report_file': report_name,
                'binding_model_id': self.env.ref('hr_appraisal.model_hr_appraisal').id,
                'binding_type': 'report',
            })

        duplicate_reports = self.env['ir.actions.report'].search([
            ('model', '=', 'hr.appraisal'),
            ('name', '=', 'Employee Appraisal Report'),
        ])
        duplicate_reports.unlink_action()

    def _sync_suggested_training_goals(self):
        """Create or refresh employee Goals from training suggestions when finalized."""
        goal_model = self.env['hr.appraisal.goal'].sudo()
        tag_model = self.env['hr.appraisal.goal.tag'].sudo()
        training_tag = tag_model.search([('name', '=ilike', 'Training')], limit=1)
        if not training_tag:
            training_tag = tag_model.create({'name': 'Training'})

        for appraisal in self:
            for suggestion in appraisal.suggested_training_goal_ids:
                goal_values = {
                    'name': suggestion.training_name,
                    'description': suggestion.description or False,
                    'deadline': suggestion.target_date or False,
                    'employee_ids': [(6, 0, appraisal.employee_id.ids)],
                    'tag_ids': [(4, training_tag.id)],
                    'source_appraisal_id': appraisal.id,
                }
                if suggestion.goal_id:
                    suggestion.goal_id.sudo().write(goal_values)
                else:
                    goal = goal_model.create(goal_values)
                    suggestion.goal_id = goal.id

    # --- RATING PARSING AND VALIDATION LOGIC ---
    @api.model
    def _extract_feedback_ratings(self, feedback_html, validate=False):
        if not feedback_html:
            return 0, []

        try:
            root = lxml_html.fragment_fromstring(feedback_html, create_parent='div')
        except (TypeError, ValueError):
            return 0, []

        found_criteria = set()
        ratings = []
        for table in root.xpath('.//table'):
            rows = table.xpath('./tr | ./thead/tr | ./tbody/tr | ./tfoot/tr')
            rating_column = None
            area_column = None
            header_index = None
            for row_index, row in enumerate(rows):
                cells = row.xpath('./th | ./td')
                header_texts = [
                    re.sub(r'[^a-z0-9]', '', ' '.join(cell.itertext()).lower())
                    for cell in cells
                ]
                candidate_area_column = next(
                    (index for index, value in enumerate(header_texts)
                     if 'performancearea' in value or 'performancecriteria' in value
                     or value in {'criteria', 'competency', 'performance'}),
                    None,
                )
                candidate_rating_column = next(
                    (index for index, value in enumerate(header_texts)
                     if 'rating' in value or 'score' in value),
                    None,
                )
                if candidate_area_column is not None and candidate_rating_column is not None:
                    area_column = candidate_area_column
                    rating_column = candidate_rating_column
                    header_index = row_index
                    break
            if rating_column is None or area_column is None or header_index is None:
                continue

            for row in rows[header_index + 1:]:
                cells = row.xpath('./th | ./td')
                if len(cells) <= max(area_column, rating_column):
                    continue
                area = re.sub(r'[^a-z0-9]', '', ' '.join(cells[area_column].itertext()).lower())
                criterion = next(
                    (key for key in self._RATING_CRITERIA if key in area),
                    None,
                )
                if not criterion or criterion in found_criteria:
                    continue

                rating_text = ' '.join(cells[rating_column].itertext()).strip()
                if rating_text.lower() in {'', '-', '–', '—', 'n/a', 'na'}:
                    continue
                match = re.fullmatch(r'\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(?:/\s*5)?\s*', rating_text)
                if not match:
                    if validate:
                        raise ValidationError(_("Enter a number from 1 to 5 in each performance rating cell."))
                    continue
                rating = float(match.group(1))
                if not 1 <= rating <= 5:
                    if validate:
                        raise ValidationError(_("Performance ratings must be between 1 and 5."))
                    continue
                found_criteria.add(criterion)
                ratings.append(rating)

        return len(found_criteria), ratings

    @api.depends(
        'employee_feedback',
        'self_rating_planning', 'self_rating_reporting', 'self_rating_delivery',
        'self_rating_problem_solving', 'self_rating_knowledge', 'self_rating_quality',
        'self_rating_attendance', 'self_rating_initiative', 'self_rating_communication',
        'self_rating_dependability',
    )
    def _compute_self_overall_performance(self):
        for rec in self:
            ratings = [
                rec[field_name] for field_name in (
                    'self_rating_planning', 'self_rating_reporting', 'self_rating_delivery',
                    'self_rating_problem_solving', 'self_rating_knowledge', 'self_rating_quality',
                    'self_rating_attendance', 'self_rating_initiative', 'self_rating_communication',
                    'self_rating_dependability',
                ) if rec[field_name] > 0
            ]
            if not ratings:
                _, ratings = self._extract_feedback_ratings(rec.employee_feedback)
            rec.self_overall_performance = sum(ratings) / len(ratings) if ratings else 0.0

    @api.depends(
        'manager_feedback',
        'mgr_rating_planning', 'mgr_rating_reporting', 'mgr_rating_delivery',
        'mgr_rating_problem_solving', 'mgr_rating_knowledge', 'mgr_rating_quality',
        'mgr_rating_attendance', 'mgr_rating_initiative', 'mgr_rating_communication',
        'mgr_rating_dependability',
    )
    def _compute_mgr_overall_performance(self):
        for rec in self:
            ratings = [
                rec[field_name] for field_name in (
                    'mgr_rating_planning', 'mgr_rating_reporting', 'mgr_rating_delivery',
                    'mgr_rating_problem_solving', 'mgr_rating_knowledge', 'mgr_rating_quality',
                    'mgr_rating_attendance', 'mgr_rating_initiative', 'mgr_rating_communication',
                    'mgr_rating_dependability',
                ) if rec[field_name] > 0
            ]
            if not ratings:
                _, ratings = self._extract_feedback_ratings(rec.manager_feedback)
            rec.mgr_overall_performance = sum(ratings) / len(ratings) if ratings else 0.0

    @api.depends(
        'employee_id', 'employee_id.contract_date_start',
        'employee_id.slip_ids.state', 'employee_id.slip_ids.date_to',
        'employee_id.slip_ids.line_ids.total', 'employee_id.slip_ids.line_ids.code',
        'employee_id.slip_ids.line_ids.salary_rule_id.name',
        'employee_id.slip_ids.line_ids.category_id.code',
    )
    def _compute_current_payroll_data(self):
        salary_rule_fields = {
            'basic': 'basic_salary_kp',
            'basicsalary': 'basic_salary_kp',
            'fuel': 'fuel_allowance_kp',
            'fuelallowance': 'fuel_allowance_kp',
            'fuelallowancekp': 'fuel_allowance_kp',
            'fuall': 'fuel_allowance_kp',
            'house': 'house_allowance_kp',
            'houseallowance': 'house_allowance_kp',
            'mobile': 'mobile_allowance_kp',
            'mobileallowance': 'mobile_allowance_kp',
            'pos': 'position_allowance_kp',
            'position': 'position_allowance_kp',
            'positionallowance': 'position_allowance_kp',
            'trantax': 'taxable_transport_allowance_kp',
            'taxabletransport': 'taxable_transport_allowance_kp',
            'taxabletransportallowance': 'taxable_transport_allowance_kp',
            'trannontax': 'non_taxable_transport_allowance_kp',
            'nontaxabletransport': 'non_taxable_transport_allowance_kp',
            'nontaxabletransportallowance': 'non_taxable_transport_allowance_kp',
            'taxable': 'taxable_salary_kp',
            'taxablesalary': 'taxable_salary_kp',
            'tax': 'income_tax_kp',
            'incometax': 'income_tax_kp',
            'loan': 'loan_advance_kp',
            'loanadvance': 'loan_advance_kp',
            'pen7': 'employee_pension_7_kp',
            'pension7': 'employee_pension_7_kp',
            'pen11': 'employee_pension_11_kp',
            'pension11': 'employee_pension_11_kp',
            'net': 'net_salary_kp',
            'netsalary': 'net_salary_kp',
        }
        current_pay_fields = tuple(salary_rule_fields.values())
        for record in self:
            employee = record.employee_id.sudo()
            record.employment_start_date = employee._get_first_contract_date() if employee else False
            values = {field_name: 0.0 for field_name in current_pay_fields}
            if employee:
                payslip = self.env['hr.payslip'].sudo().search([
                    ('employee_id', '=', employee.id),
                    ('state', 'in', ['validated', 'paid']),
                ], order='date_to desc, id desc', limit=1)
                if payslip:
                    for line in payslip.line_ids:
                        rule_code = re.sub(r'[^a-z0-9]', '', (line.code or '').lower())
                        category_code = re.sub(r'[^a-z0-9]', '', (line.category_id.code or '').lower())
                        rule_name = re.sub(r'[^a-z0-9]', '', (line.salary_rule_id.name or '').lower())
                        field_name = (
                            salary_rule_fields.get(rule_code)
                            or salary_rule_fields.get(category_code)
                            or salary_rule_fields.get(rule_name)
                        )
                        if field_name:
                            values[field_name] += line.total
            for field_name, amount in values.items():
                record[field_name] = amount

    @api.onchange('employee_id')
    def _onchange_employee_payroll_data(self):
        for record in self:
            if record.employee_id and not self.env['hr.payslip'].sudo().search_count([
                ('employee_id', '=', record.employee_id.id),
                ('state', 'in', ['validated', 'paid']),
            ]):
                return {
                    'warning': {
                        'title': _('No Completed Payslip'),
                        'message': _('This employee has no completed payslip. Current pay details cannot be loaded.'),
                    }
                }
