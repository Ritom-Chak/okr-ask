"""Names and text pools. Everything here is invented."""

from __future__ import annotations

# Parent business function -> child functions (about 10 parents, as in a real tenant).
ORG_TREE = {
    'Technology and Products': [
        'Product Engineering',
        'Product Quality',
        'Platform Engineering',
        'Data and Analytics',
        'IT Operations',
    ],
    'Sales and Marketing': [
        'Enterprise Sales',
        'Inside Sales',
        'Brand and Marketing',
        'Partnerships',
    ],
    'Customer Success': ['Customer Support', 'Onboarding', 'Account Management'],
    'Finance': ['Accounting', 'Financial Planning', 'Procurement'],
    'Human Resources': [
        'Talent Acquisition',
        'Learning and Development',
        'People Operations',
    ],
    'Operations': ['Supply Chain', 'Facilities', 'Process Excellence'],
    'Legal and Compliance': ['Legal', 'Compliance', 'Risk Management'],
    'Strategy Office': ['Strategy Planning', 'Transformation Office'],
    'Research and Innovation': ['Applied Research', 'Innovation Lab'],
    'Corporate Affairs': ['Communications', 'Sustainability'],
}

FIRST_NAMES = [
    'Aarav', 'Aditi', 'Aisha', 'Akash', 'Ananya', 'Anil', 'Arjun', 'Bhavna',
    'Chetan', 'Deepa', 'Dev', 'Divya', 'Farhan', 'Gauri', 'Harish', 'Isha',
    'Jaya', 'Karan', 'Kavya', 'Kiran', 'Lakshmi', 'Manish', 'Meera', 'Mohan',
    'Nandini', 'Neha', 'Nikhil', 'Omkar', 'Pooja', 'Pranav', 'Priya', 'Rahul',
    'Rajesh', 'Riya', 'Rohan', 'Sachin', 'Sana', 'Sanjay', 'Shreya', 'Siddharth',
    'Sneha', 'Suresh', 'Tanvi', 'Uday', 'Vandana', 'Varun', 'Vikram', 'Yash',
    'Zoya', 'Alice', 'Ben', 'Carla', 'Daniel', 'Elena', 'Felix', 'Grace',
    'Hannah', 'Ian', 'Julia', 'Kevin', 'Laura', 'Marco', 'Nina', 'Oscar',
]

LAST_NAMES = [
    'Agarwal', 'Banerjee', 'Bose', 'Chatterjee', 'Chopra', 'Das', 'Desai', 'Dutta',
    'Gupta', 'Iyer', 'Jain', 'Joshi', 'Kapoor', 'Khan', 'Kulkarni', 'Mahajan',
    'Malhotra', 'Mehta', 'Menon', 'Mishra', 'Mukherjee', 'Nair', 'Patel', 'Pillai',
    'Rao', 'Reddy', 'Roy', 'Saha', 'Sen', 'Shah', 'Sharma', 'Singh',
    'Sinha', 'Srinivasan', 'Thakur', 'Trivedi', 'Varma', 'Verma', 'Walia', 'Yadav',
    'Anderson', 'Brown', 'Clark', 'Davis', 'Evans', 'Foster', 'Garcia', 'Hughes',
]

EMAIL_DOMAIN = 'acmeindia.example'

# --- Enterprise Performance --------------------------------------------------

# focus area -> (description, strategies, goals, objective verbs+objects, key results)
# key result tuple: (title, measurement type, unit, direction, baseline range, target range)
FOCUS_AREAS = {
    'Grow Revenue': {
        'description': 'Expand revenue through new customers, markets and offerings.',
        'strategies': [
            'Win new enterprise accounts',
            'Expand into adjacent markets',
            'Grow recurring revenue',
            'Strengthen the partner channel',
        ],
        'goals': [
            'Increase annual recurring revenue',
            'Enter two new regional markets',
            'Raise average deal size',
            'Build a partner-led sales pipeline',
        ],
        'objectives': [
            'Accelerate enterprise pipeline growth',
            'Improve sales conversion across the funnel',
            'Launch a regional go-to-market plan',
            'Increase revenue from existing accounts',
            'Expand the certified partner network',
            'Shorten the sales cycle',
        ],
        'key_results': [
            ('Increase annual recurring revenue', 'Currency', 'USD M', 'up', (18, 24), (28, 36)),
            ('Grow qualified pipeline', 'Currency', 'USD M', 'up', (40, 60), (80, 110)),
            ('Raise win rate on qualified deals', 'Percentage', '%', 'up', (18, 24), (28, 35)),
            ('Reduce average sales cycle', 'Duration', 'days', 'down', (95, 120), (60, 80)),
            ('Add new enterprise customers', 'Count', 'customers', 'up', (20, 35), (55, 80)),
            ('Increase partner-sourced revenue share', 'Percentage', '%', 'up', (8, 14), (20, 28)),
            ('Raise net revenue retention', 'Percentage', '%', 'up', (102, 106), (112, 118)),
        ],
    },
    'Customer Excellence': {
        'description': 'Deliver a consistently excellent experience to every customer.',
        'strategies': [
            'Raise customer satisfaction',
            'Speed up support resolution',
            'Improve onboarding experience',
        ],
        'goals': [
            'Lift customer satisfaction scores',
            'Cut time to resolve customer issues',
            'Reduce customer churn',
            'Make onboarding faster and simpler',
        ],
        'objectives': [
            'Improve first-contact resolution',
            'Reduce customer churn in key segments',
            'Shorten customer onboarding time',
            'Increase product adoption after launch',
            'Raise customer satisfaction in support',
            'Strengthen account health monitoring',
        ],
        'key_results': [
            ('Raise customer satisfaction score', 'Score', 'points', 'up', (72, 78), (86, 92)),
            ('Increase net promoter score', 'Score', 'points', 'up', (28, 36), (45, 55)),
            ('Reduce monthly customer churn', 'Percentage', '%', 'down', (2.4, 3.2), (1.2, 1.8)),
            ('Cut average ticket resolution time', 'Duration', 'hours', 'down', (30, 40), (14, 20)),
            ('Raise first-contact resolution rate', 'Percentage', '%', 'up', (58, 66), (76, 84)),
            ('Shorten onboarding to first value', 'Duration', 'days', 'down', (35, 45), (14, 21)),
            ('Increase feature adoption among new customers', 'Percentage', '%', 'up', (34, 42), (58, 68)),
        ],
    },
    'Operational Excellence': {
        'description': 'Run faster, leaner and more reliably.',
        'strategies': [
            'Automate manual processes',
            'Improve platform reliability',
            'Optimize the supply chain',
            'Reduce operating costs',
        ],
        'goals': [
            'Improve platform reliability',
            'Reduce operating cost per unit',
            'Automate high-volume manual work',
            'Improve delivery predictability',
        ],
        'objectives': [
            'Reduce unplanned downtime',
            'Automate manual reporting and approvals',
            'Cut procurement lead times',
            'Improve release quality',
            'Lower cloud infrastructure cost',
            'Increase on-time delivery',
        ],
        'key_results': [
            ('Raise platform availability', 'Percentage', '%', 'up', (99.2, 99.5), (99.9, 99.97)),
            ('Reduce critical incidents per quarter', 'Count', 'incidents', 'down', (14, 20), (4, 8)),
            ('Cut escaped defects per release', 'Count', 'defects', 'down', (18, 26), (6, 10)),
            ('Reduce cloud cost per customer', 'Currency', 'USD', 'down', (42, 55), (28, 36)),
            ('Increase share of automated processes', 'Percentage', '%', 'up', (22, 30), (55, 70)),
            ('Shorten procurement lead time', 'Duration', 'days', 'down', (28, 36), (12, 18)),
            ('Raise on-time delivery rate', 'Percentage', '%', 'up', (82, 88), (94, 98)),
        ],
    },
    'Innovation': {
        'description': 'Create new products and capabilities ahead of the market.',
        'strategies': [
            'Build AI-assisted capabilities',
            'Run structured innovation pilots',
            'Modernize the core platform',
        ],
        'goals': [
            'Ship AI-assisted features',
            'Turn research into products faster',
            'Modernize the product platform',
            'Grow the innovation pipeline',
        ],
        'objectives': [
            'Launch AI-assisted features to customers',
            'Increase experiments reaching pilot stage',
            'Migrate legacy services to the new platform',
            'Strengthen research partnerships',
            'Raise engineering productivity',
            'Improve product discovery practices',
        ],
        'key_results': [
            ('Release AI-assisted features', 'Count', 'features', 'up', (0, 2), (6, 9)),
            ('Run innovation pilots with customers', 'Count', 'pilots', 'up', (2, 4), (10, 14)),
            ('Migrate services to the new platform', 'Percentage', '%', 'up', (10, 20), (70, 90)),
            ('Reduce idea-to-pilot time', 'Duration', 'weeks', 'down', (20, 26), (8, 12)),
            ('Raise share of revenue from new products', 'Percentage', '%', 'up', (6, 10), (16, 22)),
            ('Increase deployment frequency', 'Count', 'deploys/week', 'up', (6, 10), (24, 36)),
        ],
    },
    'People and Culture': {
        'description': 'Attract, grow and keep great people.',
        'strategies': [
            'Strengthen hiring and onboarding',
            'Grow leadership and skills',
            'Improve employee engagement',
        ],
        'goals': [
            'Hire critical roles faster',
            'Raise employee engagement',
            'Build future leadership',
            'Retain top talent',
        ],
        'objectives': [
            'Fill critical open roles',
            'Improve new-hire ramp-up',
            'Raise engagement in every function',
            'Expand skills development programs',
            'Reduce regretted attrition',
            'Build an internal leadership pipeline',
        ],
        'key_results': [
            ('Reduce time to hire critical roles', 'Duration', 'days', 'down', (55, 70), (30, 40)),
            ('Raise employee engagement score', 'Score', 'points', 'up', (64, 70), (78, 86)),
            ('Reduce regretted attrition', 'Percentage', '%', 'down', (11, 15), (5, 8)),
            ('Increase training hours per employee', 'Duration', 'hours', 'up', (12, 18), (32, 44)),
            ('Fill leadership roles internally', 'Percentage', '%', 'up', (30, 40), (55, 70)),
            ('Shorten new-hire time to productivity', 'Duration', 'days', 'down', (80, 100), (45, 60)),
        ],
    },
    'Risk and Compliance': {
        'description': 'Protect the business and meet every obligation.',
        'strategies': [
            'Strengthen security posture',
            'Meet regulatory requirements',
            'Improve risk visibility',
        ],
        'goals': [
            'Achieve required certifications',
            'Reduce security exposure',
            'Close audit findings on time',
            'Improve risk reporting',
        ],
        'objectives': [
            'Close open audit findings',
            'Reduce critical security vulnerabilities',
            'Complete compliance certifications',
            'Strengthen vendor risk reviews',
            'Improve policy training coverage',
            'Increase risk reporting accuracy',
        ],
        'key_results': [
            ('Close audit findings within deadline', 'Percentage', '%', 'up', (55, 65), (92, 100)),
            ('Reduce open critical vulnerabilities', 'Count', 'vulnerabilities', 'down', (32, 44), (4, 8)),
            ('Complete required certifications', 'Count', 'certifications', 'up', (0, 1), (3, 4)),
            ('Raise policy training completion', 'Percentage', '%', 'up', (68, 76), (95, 100)),
            ('Review high-risk vendors', 'Percentage', '%', 'up', (35, 45), (90, 100)),
            ('Cut mean time to patch critical issues', 'Duration', 'days', 'down', (21, 30), (5, 9)),
        ],
    },
}

INITIATIVE_TITLES = [
    'Customer Data Platform', 'Partner Portal Launch', 'Support Automation Program',
    'Onboarding Redesign', 'Cloud Cost Optimization', 'Release Pipeline Modernization',
    'AI Assistant Pilot', 'Regional Expansion Playbook', 'Talent Pipeline Program',
    'Security Hardening Program', 'Compliance Automation', 'Vendor Consolidation',
    'Pricing and Packaging Review', 'Self-Service Analytics', 'Knowledge Base Overhaul',
    'Quality Engineering Uplift', 'Account Health Scoring', 'Leadership Academy',
    'Workflow Automation Suite', 'Mobile Experience Revamp', 'Data Governance Program',
    'Sales Enablement Hub', 'Incident Response Readiness', 'Developer Productivity Program',
    'Customer Success Playbook', 'Procurement Digitization', 'Employee Experience Program',
    'Platform Reliability Program', 'Market Intelligence Engine', 'Sustainability Reporting',
]

INITIATIVE_DOMAINS = ['Technology', 'Commercial', 'Operations', 'People', 'Risk', 'Customer']
INITIATIVE_PHASES = ['Discovery', 'Planning', 'Execution', 'Rollout', 'Closure']

PROJECT_NAMES = [
    'Checkout Revamp', 'Customer Portal Redesign', 'Billing Engine Upgrade',
    'Single Sign-On Rollout', 'Data Warehouse Migration', 'Support Chatbot',
    'Onboarding Wizard', 'Partner API Gateway', 'Mobile App v2', 'Reporting Dashboard',
    'Release Automation', 'Access Review Automation', 'Vendor Risk Tracker',
    'Contract Management Tool', 'Recruitment Workflow', 'Learning Platform Integration',
    'Inventory Forecasting', 'Warehouse Scheduling', 'Pricing Engine', 'Quote-to-Cash Cleanup',
    'Knowledge Base Migration', 'Identity Provider Upgrade', 'Customer Health Score',
    'Search Relevance Improvements', 'Notification Service', 'Audit Evidence Collection',
    'Expense Management Rollout', 'Cloud Landing Zone', 'Observability Stack',
    'Disaster Recovery Drill', 'Payment Gateway Migration', 'CRM Consolidation',
    'Usage Analytics Pipeline', 'Compliance Training Portal', 'Procurement Approval Flow',
    'Regional Pricing Rollout', 'Self-Service Returns', 'Field Service App',
    'Performance Review Redesign', 'Event Streaming Platform', 'API Rate Limiting',
    'Fraud Detection Pilot', 'Document Digitization', 'Community Forum Launch',
    'Test Automation Framework', 'Feature Flag Service', 'Sandbox Environment',
    'Supplier Portal', 'Carbon Reporting', 'Intranet Refresh',
]

PROJECT_TYPES = [
    'Internal', 'External', 'Capital', 'BAU', 'Maintenance', 'Implementation',
    'Research and Development', 'Regulatory', 'Migration',
]

PROJECT_STATUS_BY_CATEGORY = {
    'NOT STARTED': ['Not Started', 'Pending Business', 'Assessment', 'Planning', 'Approved'],
    'IN PROGRESS': ['In Progress', 'In Progress', 'In Progress', 'Procurement', 'Live'],
    'ON HOLD': ['On Hold'],
    'COMPLETED': ['Completed', 'Delivered', 'Closed'],
    'CANCELLED': ['Cancelled'],
}

MILESTONE_TITLES = [
    'Requirements signed off', 'Design approved', 'Architecture review complete',
    'Vendor contract signed', 'Prototype demo', 'Development complete',
    'Integration testing complete', 'User acceptance testing', 'Security review passed',
    'Pilot launch', 'Data migration complete', 'Training delivered',
    'Go-live', 'Hypercare complete', 'Handover to operations',
]

DELIVERABLE_TITLES = [
    'Business requirements document', 'Solution design', 'Test plan', 'Data model',
    'API specification', 'User interface mockups', 'Migration runbook', 'Training materials',
    'Release notes', 'Security assessment report', 'Performance test report',
    'Deployment guide', 'Vendor statement of work', 'Change impact analysis',
    'Rollout communication plan', 'Support handover pack', 'Configuration workbook',
    'Dashboard specification', 'Integration test results', 'Operations runbook',
]

APPROVAL_TITLES = [
    'Budget change request', 'Vendor selection approval', 'Scope change approval',
    'Go-live readiness sign-off', 'Security exception request', 'Resource allocation approval',
]

DEPENDENCIES = [
    'the vendor', 'the infrastructure team', 'finance', 'legal', 'the security team',
    'the data team', 'procurement', 'the platform team', 'the design team', 'the business owner',
]
