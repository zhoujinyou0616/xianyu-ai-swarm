const fs = require("fs");
const path = require("path");
const {
  AlignmentType,
  BorderStyle,
  Document,
  Footer,
  HeadingLevel,
  LevelFormat,
  Packer,
  PageNumber,
  Paragraph,
  ShadingType,
  Table,
  TableCell,
  TableRow,
  TextRun,
  WidthType,
} = require("docx");

const outputPath = path.resolve(
  "/Users/eugene/ownerspace/xianyu-ai-swarm/docs/闲鱼AI客服当前功能说明_2026-03-24.docx"
);

const font = "Microsoft YaHei";

const border = { style: BorderStyle.SINGLE, size: 1, color: "D9D9D9" };
const cellBorders = {
  top: border,
  bottom: border,
  left: border,
  right: border,
};

const p = (text, options = {}) =>
  new Paragraph({
    spacing: { after: 140, ...options.spacing },
    children: [new TextRun({ text, font, size: 22, ...options.run })],
    ...options.paragraph,
  });

const bullet = (text) =>
  new Paragraph({
    numbering: { reference: "bullet-list", level: 0 },
    spacing: { after: 90 },
    children: [new TextRun({ text, font, size: 22 })],
  });

const numbered = (text) =>
  new Paragraph({
    numbering: { reference: "numbered-list", level: 0 },
    spacing: { after: 90 },
    children: [new TextRun({ text, font, size: 22 })],
  });

const tableHeaderCell = (text, width) =>
  new TableCell({
    width: { size: width, type: WidthType.DXA },
    borders: cellBorders,
    shading: { fill: "EAF2F8", type: ShadingType.CLEAR },
    children: [
      new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text, font, size: 22, bold: true })],
      }),
    ],
  });

const tableBodyCell = (text, width) =>
  new TableCell({
    width: { size: width, type: WidthType.DXA },
    borders: cellBorders,
    children: [
      new Paragraph({
        children: [new TextRun({ text, font, size: 21 })],
      }),
    ],
  });

const summaryRows = [
  ["系统整体", "已可运行", "App、后端 API 与 Web 管理端均可启动，当前以 App 端为主进行演示与验证。"],
  ["消息中心", "已可演示，已接后端", "支持会话列表、消息详情、手动发送消息、AI 建议回复。"],
  ["商品管理", "已可演示，已接后端", "支持商品列表、商品详情、库存与状态展示，保留编辑与知识库入口。"],
  ["客户管理", "已有页面与接口原型", "支持客户列表、客户画像详情页代码、标签与偏好信息展示。"],
  ["营销中心", "已有入口与后端能力", "提供朋友圈文案、商品优化、促销活动三类业务入口。"],
  ["采购管理", "已有入口与后端能力", "提供库存状态、需求预测、采购建议等功能原型。"],
  ["发货管理", "已有入口与后端能力", "提供快递选择、标签生成、物流跟踪能力。"],
  ["统计看板", "代码已完成，当前未挂载主导航", "提供今日消息、订单、收入等总览统计。"],
  ["设置中心", "代码已完成，当前未挂载主导航", "提供 AI 配置、通知配置、帮助与关于等页面。"],
  ["认证能力", "后端原型已完成", "已具备注册、登录、登出、个人资料接口，当前为原型实现。"],
  ["WebSocket 推送", "后端已完成，App 暂未接入", "支持连接建立、会话订阅、新消息通知、AI 回复通知。"],
  ["多智能体架构", "架构已完成，联动仍在继续", "已实现感知、记忆、大脑、行动四层协调器及测试链路。"],
];

const detailSections = [
  {
    title: "1. 消息中心",
    intro:
      "这是当前版本中最接近真实业务闭环的模块，也是 App 端最适合直接演示给老师确认的核心功能。",
    items: [
      "会话列表：可以看到客户名称、客户等级、最近一条消息、未读数量等基础信息。",
      "消息详情：支持查看会话消息记录，并区分客户消息与 AI/商家回复。",
      "AI 建议回复：系统会给出一条建议回复，运营人员可以一键带入输入框后再发送。",
      "手动发送消息：可以在详情页输入内容并发送，发送后会重新刷新会话内容。",
      "当前状态说明：该模块已接后端接口，适合作为第一优先确认模块；其中 AI 建议目前更偏“原型建议回复”，还不是完全自动决策闭环。",
    ],
  },
  {
    title: "2. 商品管理",
    intro:
      "商品管理模块已经具备基本查看能力，重点用于支持客服在回复客户时快速了解商品信息。",
    items: [
      "商品列表：支持查看商品名称、价格、库存和销售状态。",
      "商品详情：可查看商品基础信息、分类、描述等内容。",
      "商品知识库入口：界面中保留了知识库展示与更新入口，用于后续沉淀商品卖点、规格、FAQ 等内容。",
      "当前状态说明：列表和详情已经有后端支撑，编辑商品与更新知识库按钮目前更偏预留入口。",
    ],
  },
  {
    title: "3. 客户管理",
    intro:
      "客户管理模块的目标是帮助客服快速识别客户价值和沟通策略，目前已经形成客户列表与画像页面的基本框架。",
    items: [
      "客户列表：展示客户等级、消息数量、累计消费金额和标签信息。",
      "客户画像详情：页面结构已具备，包含客户标签、偏好、联系信息等展示区域。",
      "运营动作入口：页面中保留了“发送消息”“编辑标签”等操作入口。",
      "当前状态说明：这一模块已经体现出“客户分层+画像”的方向，但部分字段和前后端联调还可以继续完善。",
    ],
  },
  {
    title: "4. 营销中心",
    intro:
      "营销中心用于把客服能力向“促成交、促转化”延伸，目前已经具备清晰的功能方向和后端接口雏形。",
    items: [
      "朋友圈文案生成：用于生成适合发朋友圈的推广文案。",
      "商品优化：用于优化商品标题和描述，提高商品转化效率。",
      "促销活动：用于创建促销活动或折扣策略。",
      "当前状态说明：当前 App 端更多是业务入口与演示页面，后端已经有对应接口原型，但整条营销流程还未完全闭环。",
    ],
  },
  {
    title: "5. 采购管理",
    intro:
      "采购管理模块体现的是“客服系统不仅回复消息，也能反向辅助经营决策”的方向。",
    items: [
      "库存状态查看：展示总商品数、低库存、缺货等基础信息。",
      "需求预测：后端已提供未来需求预测接口原型。",
      "采购清单：后端已提供建议采购商品与数量的接口原型。",
      "库存结构优化：后端已提供优化库存结构的建议接口。",
      "当前状态说明：这一模块已经明确业务方向，适合教授确认是否保留在第一版范围内。",
    ],
  },
  {
    title: "6. 发货管理",
    intro:
      "发货管理模块用于把售前沟通延伸到成交后的履约环节，目前已有基础能力原型。",
    items: [
      "智能快递选择：后端已提供根据商品和目的地推荐快递的接口原型。",
      "发货标签生成：后端已提供生成物流单号/标签的接口原型。",
      "物流跟踪：后端已提供物流状态查询接口。",
      "当前状态说明：App 页面目前以展示和入口为主，适合确认这一方向是否符合项目目标。",
    ],
  },
  {
    title: "7. 统计看板",
    intro:
      "统计模块代码已经存在，主要用于给运营人员一个简洁的经营概览。",
    items: [
      "今日消息：展示当天消息数量及趋势。",
      "今日订单：展示当天订单数量及趋势。",
      "今日收入：展示当天收入及趋势。",
      "当前状态说明：页面代码和后端概览接口都已具备，但当前版本没有放到主导航中。",
    ],
  },
  {
    title: "8. 设置中心",
    intro:
      "设置模块已经有独立页面代码，核心是控制 AI 回复策略和通知策略。",
    items: [
      "AI 配置：包括自动回复开关、模型、折扣率、温度等配置项。",
      "通知配置：包括推送、声音、免打扰时段、消息提醒等开关。",
      "帮助与关于：预留帮助反馈和版本说明入口。",
      "当前状态说明：设置页面代码已经存在，但当前版本尚未挂到主导航，且部分配置字段还可以继续联调。",
    ],
  },
  {
    title: "9. 认证、实时推送与多智能体支撑",
    intro:
      "虽然当前演示重点在 App 端，但后台已经具备一部分支撑能力，说明项目并不是单纯的静态页面。",
    items: [
      "认证原型：后端已提供注册、登录、登出、个人资料接口，用于支撑后续账号体系。",
      "WebSocket 推送：后端已实现连接管理、会话订阅、新消息推送、AI 回复推送。",
      "多智能体协调器：已实现感知、记忆、大脑、行动等层级的协调器与测试链路。",
      "当前状态说明：这些能力证明系统架构已经搭起来，但 App 端还没有全部接入到实际交互流程中。",
    ],
  },
];

const confirmItems = [
  "消息中心是否应该作为第一版最核心的演示与验收功能。",
  "商品管理、客户管理中的字段与信息维度是否符合教授预期。",
  "营销、采购、发货三个模块是否需要全部保留在当前版本，还是先聚焦其中一部分。",
  "统计看板和设置中心是否应在下一版放入主导航，作为正式功能入口。",
  "AI 回复在当前阶段是否以“建议回复+人工确认”为主，还是要继续推进到更自动化的闭环。",
];

const overviewBullets = [
  "项目当前以 App 端为主，采用 React Native Expo 实现移动端界面。",
  "后端采用 FastAPI，已提供消息、商品、客户、配置、营销、采购、发货等接口。",
  "数据层已落地 SQLite 模型，涵盖客户、商品、消息、交易、营销活动等核心对象。",
  "系统已具备 WebSocket 推送和多智能体协调器的基础架构，为后续智能化升级预留空间。",
];

const doc = new Document({
  creator: "OpenAI Codex",
  title: "闲鱼 AI 客服当前功能说明",
  description: "供项目评审与功能确认使用",
  styles: {
    default: {
      document: {
        run: {
          font,
          size: 22,
          color: "222222",
        },
      },
    },
    paragraphStyles: [
      {
        id: "Title",
        name: "Title",
        basedOn: "Normal",
        run: { font, size: 36, bold: true, color: "17365D" },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 120, after: 180 } },
      },
      {
        id: "Heading1",
        name: "Heading 1",
        basedOn: "Normal",
        next: "Normal",
        quickFormat: true,
        run: { font, size: 30, bold: true, color: "1F497D" },
        paragraph: { spacing: { before: 220, after: 140 }, outlineLevel: 0 },
      },
      {
        id: "Heading2",
        name: "Heading 2",
        basedOn: "Normal",
        next: "Normal",
        quickFormat: true,
        run: { font, size: 26, bold: true, color: "365F91" },
        paragraph: { spacing: { before: 160, after: 120 }, outlineLevel: 1 },
      },
    ],
  },
  numbering: {
    config: [
      {
        reference: "bullet-list",
        levels: [
          {
            level: 0,
            format: LevelFormat.BULLET,
            text: "•",
            alignment: AlignmentType.LEFT,
            style: { paragraph: { indent: { left: 720, hanging: 360 } } },
          },
        ],
      },
      {
        reference: "numbered-list",
        levels: [
          {
            level: 0,
            format: LevelFormat.DECIMAL,
            text: "%1.",
            alignment: AlignmentType.LEFT,
            style: { paragraph: { indent: { left: 720, hanging: 360 } } },
          },
        ],
      },
    ],
  },
  sections: [
    {
      properties: {
        page: {
          margin: { top: 1440, right: 1080, bottom: 1440, left: 1080 },
        },
      },
      footers: {
        default: new Footer({
          children: [
            new Paragraph({
              alignment: AlignmentType.CENTER,
              children: [
                new TextRun({ text: "闲鱼 AI 客服当前功能说明  |  第 ", font, size: 18, color: "666666" }),
                new TextRun({ children: [PageNumber.CURRENT], font, size: 18, color: "666666" }),
                new TextRun({ text: " 页", font, size: 18, color: "666666" }),
              ],
            }),
          ],
        }),
      },
      children: [
        new Paragraph({
          heading: HeadingLevel.TITLE,
          children: [new TextRun({ text: "闲鱼 AI 客服当前功能说明", font })],
        }),
        p("文档用途：供沈阳教授确认当前版本功能范围与方向（以 App 端为主）", {
          paragraph: { alignment: AlignmentType.CENTER },
          run: { size: 22, color: "555555" },
        }),
        p("版本日期：2026 年 3 月 24 日", {
          paragraph: { alignment: AlignmentType.CENTER },
          run: { size: 20, color: "777777" },
        }),
        p("一、项目当前状态概览", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        p(
          "当前项目已经形成“移动端 App + 后端 API + 数据模型 + 实时推送/智能体基础架构”的整体雏形。其中，App 端已经能够进入页面并完成基础演示，后端服务也已经可以运行并返回核心接口数据。"
        ),
        ...overviewBullets.map(bullet),
        p("二、已实现功能总览", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        p("为了便于快速确认，下面将当前已具备的功能按“状态 + 简介”的方式整理如下："),
        new Table({
          columnWidths: [1500, 2200, 5660],
          margins: { top: 80, bottom: 80, left: 120, right: 120 },
          rows: [
            new TableRow({
              tableHeader: true,
              children: [
                tableHeaderCell("功能模块", 1500),
                tableHeaderCell("当前状态", 2200),
                tableHeaderCell("简单介绍", 5660),
              ],
            }),
            ...summaryRows.map((row) =>
              new TableRow({
                children: [
                  tableBodyCell(row[0], 1500),
                  tableBodyCell(row[1], 2200),
                  tableBodyCell(row[2], 5660),
                ],
              })
            ),
          ],
        }),
        p("三、各功能的简单介绍", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        ...detailSections.flatMap((section) => [
          new Paragraph({
            heading: HeadingLevel.HEADING_2,
            children: [new TextRun({ text: section.title, font })],
          }),
          p(section.intro),
          ...section.items.map(bullet),
        ]),
        p("四、当前版本的总体判断", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        p(
          "从当前代码与运行情况来看，这个项目已经不是单纯的页面展示，而是具备了一定可运行能力的业务原型。尤其是消息中心、商品管理、部分客户管理接口，已经可以较为直接地展示“AI 闲鱼智能客服”的核心思路。"
        ),
        p(
          "同时也需要实事求是地说明：营销、采购、发货、统计、设置、实时推送、多智能体联动等能力，目前所处阶段并不完全一致。有的已经形成 App 页面和后端接口，有的主要还是业务方向明确、入口搭好、等待进一步联调。"
        ),
        p("五、建议教授重点确认的问题", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        p("下面这些问题建议教授重点给出反馈，以便后续开发更聚焦："),
        ...confirmItems.map(numbered),
        p("六、结论", { paragraph: { heading: HeadingLevel.HEADING_1 } }),
        p(
          "如果从“当前已经做出了什么”来评价，本项目已经完成了 App 端核心框架、主要业务模块入口、核心后端接口、数据模型和智能化架构雏形。"
        ),
        p(
          "如果从“下一步最值得继续打磨什么”来评价，建议优先围绕消息中心、商品管理、客户画像这三条主线继续深化，把它们做成一条更完整、可验证、可复用的业务闭环。"
        ),
      ],
    },
  ],
});

Packer.toBuffer(doc).then((buffer) => {
  fs.writeFileSync(outputPath, buffer);
  console.log(outputPath);
});
