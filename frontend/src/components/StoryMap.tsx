import { useQuery } from '@tanstack/react-query'
import {
  Controls,
  Handle,
  Position,
  ReactFlow,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type Viewport,
} from '@xyflow/react'
// 라이브러리가 쓰는 기본 모양새. 이 파일을 늦게 불러오므로 이 CSS도 함께 늦게 옴
import '@xyflow/react/dist/style.css'
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { fetchStoryMap, type StoryMapNode } from '../api/stories.ts'
import { CaretUp } from './icons.tsx'
import Notice from './Notice.tsx'

// 작은지도(미니맵) = 이야기(스토리) 한 편의 가지 모양 전체 (F-16, PM 결정 2026-11-26)
//
// 깊이는 위 → 아래, 같은 깊이의 가지는 왼쪽 → 오른쪽으로 펼침. 아래로 내린 이유:
//  - 문장 칸은 가로로 길고(미리보기 20자) 세로로 짧음 → 깊이를 짧은 쪽에 두면
//    한 문장마다 92px씩만 늘어남(옆으로 뉘면 184px) → 수백 문장짜리도 훨씬 덜 길어짐
//  - 책처럼 이야기가 아래로 흐름 → 첫 문장에서 지금 문장까지의 길이 위에서 아래로 읽힘
//
// 자리 계산은 depth·parent_id로 직접 함 (배치 라이브러리 없이, 목록을 세 번 훑어서)
// 무거운 라이브러리라 이 파일만 늦게 불러옴 → SentenceReadPage의 lazy/Suspense
// 칸 높이는 이 파일을 담는 쪽(읽기 화면)이 정함 → 여기서는 h-full로 그 칸을 채움

// 문장 칸 크기와 칸 사이 간격 (px)
const NODE_WIDTH = 164
const NODE_HEIGHT = 56
// 나란한 가지 사이 = 칸 너비 + 숨 쉴 틈 / 깊이 한 칸 = 칸 높이 + 선이 지날 틈
const COLUMN = NODE_WIDTH + 20
const ROW = NODE_HEIGHT + 36
// 전체를 넣을 때 테두리에 남길 여백
const FIT_PADDING = 0.12
// 가장 많이 줄일 수 있는 배율. 문장 400개짜리 넓은 가지(폭 5만px)도 들어갈 만큼 낮게
const MIN_ZOOM = 0.02
// 이보다 더 줄여야 전체가 들어온다면 글자를 읽을 수 없음 → 전체 대신 지금 문장 중심으로
const READABLE_ZOOM = 0.35
// 서버가 미리보기를 자르는 길이 → 딱 이 길이면 뒤에 더 있다는 뜻 (…을 붙임)
const PREVIEW_LENGTH = 20

// 라이브러리가 단추에 붙이는 영어 설명을 우리말로 (화면 읽기 프로그램용)
const CONTROL_LABELS = {
  'controls.ariaLabel': '지도 확대·축소',
  'controls.zoomIn.ariaLabel': '확대',
  'controls.zoomOut.ariaLabel': '축소',
  'controls.fitView.ariaLabel': '전체 보기',
}

// 'current' 지금 읽는 문장 · 'path' 첫 문장에서 지금 문장까지의 길 · 'off' 아직 안 간 가지
type Mark = 'current' | 'path' | 'off'

type MapNodeData = {
  preview: string | null
  status: StoryMapNode['status']
  upCount: number
  // 여기서 갈래가 끝났는지 (D-105) → 칸 아래에 굵은 밑줄 + 작은 '끝'
  ended: boolean
  // 그 갈래가 도서관의 책인지 (D-107) → 같은 밑줄을 두 줄로, 작은 글자는 '도서관'
  published: boolean
  mark: Mark
  onSelect: (id: number) => void
}

type SentenceNode = Node<MapNodeData, 'sentence'>

type PaneSize = { width: number; height: number }

type Graph = {
  nodes: SentenceNode[]
  edges: Edge[]
  // 그림 전체가 차지하는 네모 — 처음 보여 줄 자리를 정할 때 씀
  bounds: { x: number; y: number; width: number; height: number }
  // 전체가 화면에 안 들어올 때 가운데 둘 자리 (지금 문장, 없으면 첫 문장)
  focus: { x: number; y: number } | null
}

export default function StoryMap({
  storyId,
  currentId,
  publishedEndingId,
}: {
  storyId: number
  // 지금 읽고 있는 문장 — 주소가 망가졌을 때는 없을 수 있음
  currentId?: number
  // 책이 된 갈래의 끝 문장 (D-107). 읽기 화면이 지금 갈래에 대해서만 알려 줄 수 있으므로
  // 지도는 **지금 읽는 갈래**의 책 표시만 그린다 (다른 갈래의 책은 도서관에서 볼 수 있음)
  publishedEndingId?: number
}) {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  // 처음 보여 줄 자리를 우리가 직접 정하려면 칸 크기를 먼저 알아야 함
  // (라이브러리의 '전체 넣기'에 맡기면 언제 끝나는지 알 수 없어 지금 문장 중심이 덮여 버림)
  const pane = useRef<HTMLDivElement>(null)
  const [paneSize, setPaneSize] = useState<PaneSize | null>(null)

  // 그려지기 전에 재므로 화면이 한 번 잘못 그려졌다 고쳐지는 일이 없음
  useLayoutEffect(() => {
    const element = pane.current
    if (!element) return

    const measure = () => {
      const width = element.clientWidth
      const height = element.clientHeight
      setPaneSize((previous) =>
        // 너비가 그대로면 그냥 둠 — 폰에서 주소창이 숨었다 나타나며 높이만 바뀔 때
        // 보던 자리가 튀지 않게 (넓게 보기를 켜고 끌 때만 다시 잡음)
        previous && previous.width === width ? previous : { width, height },
      )
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // 이야기를 열 때 한 번만 받음 (이야기 크기와 상관없이) → 확대·끌기는 받아 둔 것으로 처리
  const mapQuery = useQuery({
    queryKey: ['story-map', storyId],
    queryFn: ({ signal }) => fetchStoryMap(storyId, signal),
  })

  // 점을 누르면 그 문장으로. 작은지도 탭에 그대로 머무르고 넓게 보기(wide)도 유지 (2026-11-26)
  // → 왼쪽 이야기 책이 따라오고, 읽는 사람은 계속 지도를 돌아다닐 수 있음
  const select = useCallback(
    (id: number) => {
      if (id === currentId) return
      // 지금 주소에서 시작해야 같이 붙어 있는 wide 값이 떨어져 나가지 않음
      const params = new URLSearchParams(searchParams)
      params.set('tab', 'map')
      navigate(`/s/${id}?${params}`)
    },
    [currentId, navigate, searchParams],
  )

  const graph = useMemo(
    () =>
      mapQuery.data
        ? buildGraph(mapQuery.data.items, currentId, select, publishedEndingId)
        : null,
    [mapQuery.data, currentId, select, publishedEndingId],
  )

  return (
    // 칸 높이는 읽기 화면이 정해 줌 → 여기서는 그 칸을 가득 채우고 크기만 잼
    <div ref={pane} className="h-full w-full">
      {mapQuery.isPending || !paneSize ? (
        <PaneSkeleton />
      ) : mapQuery.isError ? (
        <div className="flex h-full items-center justify-center p-4">
          <Notice message={mapQuery.error.message}>
            <button type="button" onClick={() => mapQuery.refetch()} className="underline">
              다시 시도
            </button>
          </Notice>
        </div>
      ) : !graph || graph.nodes.length === 0 ? (
        <div className="flex h-full items-center justify-center p-4">
          <Notice message="아직 지도에 그릴 문장이 없어요." />
        </div>
      ) : (
        <ReactFlow
          nodes={graph.nodes}
          edges={graph.edges}
          nodeTypes={NODE_TYPES}
          // 자리는 우리가 계산함 → 끌어 옮기기·잇기·고르기는 끔 (확대와 끌어 움직이기만 씀)
          nodesDraggable={false}
          nodesConnectable={false}
          // 칸 안에 누를 수 있는 단추를 두었으므로 칸 자체는 탭 순서에서 뺌 (한 칸에 두 번 멈추지 않게)
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          // 바퀴를 굴리면 지도가 아니라 페이지가 움직임 → 지도 위에서 페이지 읽기가 막히지 않게
          // 확대는 두 손가락·Ctrl+바퀴·왼쪽 아래 단추로
          zoomOnScroll={false}
          preventScrolling={false}
          // 아주 많이 줄일 수 있게 둠 → 문장 수백 개짜리도 '전체 보기' 단추로 가지 모양 전체가 들어옴
          minZoom={MIN_ZOOM}
          maxZoom={1.6}
          // 처음 보여 줄 자리. 라이브러리의 fitView에 맡기지 않고 직접 정함 (아래 설명)
          defaultViewport={openingViewport(graph, paneSize)}
          ariaLabelConfig={CONTROL_LABELS}
        >
          <ReopenOnWidthChange graph={graph} paneSize={paneSize} />
          <Controls showInteractive={false} position="bottom-left" />
        </ReactFlow>
      )}
    </div>
  )
}

// 칸 너비가 바뀌면(= 넓게 보기를 켜거나 끄면) 처음 자리를 다시 잡아 줌
// 넓게 보기는 "지도에 자리를 더 주겠다"는 뜻이므로, 넓어진 만큼 크게 보여 주는 게 맞음
function ReopenOnWidthChange({ graph, paneSize }: { graph: Graph; paneSize: PaneSize }) {
  const { setViewport } = useReactFlow()
  // 처음 너비는 defaultViewport가 이미 맞춰 두었으므로 건너뜀
  const applied = useRef(paneSize.width)

  useEffect(() => {
    if (applied.current === paneSize.width) return
    applied.current = paneSize.width
    setViewport(openingViewport(graph, paneSize))
  }, [graph, paneSize, setViewport])

  return null
}

// 처음 보여 줄 자리 (2026-11-26)
// - 이야기 전체가 알아볼 만한 크기로 들어오면 전체를 (본래 크기보다 키우지는 않음)
// - 그만큼 줄여야 한다면 글자가 먼지처럼 되므로, 지금 읽는 문장을 가운데 두고 본래 크기로
//   (전체 모양이 궁금하면 왼쪽 아래 '전체 보기' 단추로 언제든 볼 수 있음)
// 라이브러리의 fitView는 언제 끝나는지 알 수 없어 우리 결정을 덮어쓰므로 직접 계산함
function openingViewport(graph: Graph, pane: PaneSize): Viewport {
  const { bounds } = graph
  const room = 1 - FIT_PADDING * 2
  const fitZoom = Math.min(
    (pane.width * room) / Math.max(bounds.width, 1),
    (pane.height * room) / Math.max(bounds.height, 1),
    1,
  )

  if (fitZoom >= READABLE_ZOOM) {
    return {
      zoom: fitZoom,
      x: pane.width / 2 - (bounds.x + bounds.width / 2) * fitZoom,
      y: pane.height / 2 - (bounds.y + bounds.height / 2) * fitZoom,
    }
  }

  const focus = graph.focus ?? {
    x: bounds.x + bounds.width / 2,
    y: bounds.y + bounds.height / 2,
  }
  return { zoom: 1, x: pane.width / 2 - focus.x, y: pane.height / 2 - focus.y }
}

// 받아 온 줄 목록을 훑어 자리와 선까지 만듦
// 서버가 깊이 오름차순(부모가 자식보다 먼저)으로 보내므로 정렬도 재귀도 필요 없음
function buildGraph(
  items: StoryMapNode[],
  currentId: number | undefined,
  onSelect: (id: number) => void,
  publishedEndingId?: number,
): Graph {
  const indexById = new Map<number, number>()
  for (let index = 0; index < items.length; index += 1) indexById.set(items[index].id, index)

  // ① 자식 목록 모으기
  const childIndexes: number[][] = items.map(() => [])
  const rootIndexes: number[] = []
  for (let index = 0; index < items.length; index += 1) {
    const parentId = items[index].parent_id
    const parentIndex = parentId === null ? undefined : indexById.get(parentId)
    if (parentIndex === undefined) rootIndexes.push(index)
    else childIndexes[parentIndex].push(index)
  }

  // ② 가지 폭(span) = 그 아래 매달린 끝 문장 수. 뒤에서부터 세면 자식이 이미 다 세어져 있음
  const span = new Array<number>(items.length).fill(1)
  for (let index = items.length - 1; index >= 0; index -= 1) {
    const children = childIndexes[index]
    if (children.length === 0) continue
    let total = 0
    for (const child of children) total += span[child]
    span[index] = total
  }

  // ③ 왼쪽 끝 자리(slot) 나눠 주기. 앞에서부터 하면 부모 자리가 이미 정해져 있음
  //    → 부모는 자기 가지가 차지한 폭의 가운데에 놓이고, 형제끼리는 절대 겹치지 않음
  const slot = new Array<number>(items.length).fill(0)
  let rootCursor = 0
  for (const root of rootIndexes) {
    slot[root] = rootCursor
    rootCursor += span[root]
  }
  for (let index = 0; index < items.length; index += 1) {
    let cursor = slot[index]
    for (const child of childIndexes[index]) {
      slot[child] = cursor
      cursor += span[child]
    }
  }

  // 지금 문장에서 부모를 따라 첫 문장까지 거슬러 올라간 길 = 지도에 굵게 그릴 줄기
  const pathIds = new Set<number>()
  if (currentId !== undefined) {
    let cursor = indexById.get(currentId)
    while (cursor !== undefined) {
      const item = items[cursor]
      // 혹시 모를 고리(순환)에 갇히지 않게
      if (pathIds.has(item.id)) break
      pathIds.add(item.id)
      cursor = item.parent_id === null ? undefined : indexById.get(item.parent_id)
    }
  }

  const nodes: SentenceNode[] = []
  const edges: Edge[] = []
  let focus: Graph['focus'] = null
  let firstCenter: Graph['focus'] = null
  let minX = Infinity
  let maxX = -Infinity
  let maxY = 0

  for (let index = 0; index < items.length; index += 1) {
    const item = items[index]
    // React Flow의 자리는 칸의 왼쪽 위 → 가운데에서 반 칸을 뺌
    const x = (slot[index] + span[index] / 2) * COLUMN - NODE_WIDTH / 2
    const y = item.depth * ROW
    const mark: Mark = item.id === currentId ? 'current' : pathIds.has(item.id) ? 'path' : 'off'

    if (x < minX) minX = x
    if (x + NODE_WIDTH > maxX) maxX = x + NODE_WIDTH
    if (y + NODE_HEIGHT > maxY) maxY = y + NODE_HEIGHT

    nodes.push({
      id: String(item.id),
      type: 'sentence',
      position: { x, y },
      // 크기를 미리 알려 주면 라이브러리가 재지 않아도 전체 넣기가 바로 됨
      width: NODE_WIDTH,
      height: NODE_HEIGHT,
      style: NODE_STYLE,
      data: {
        preview: item.preview,
        status: item.status,
        upCount: item.up_count,
        ended: item.ended,
        published: item.id === publishedEndingId,
        mark,
        onSelect,
      },
    })

    const center = { x: x + NODE_WIDTH / 2, y: y + NODE_HEIGHT / 2 }
    if (mark === 'current') focus = center
    if (item.parent_id === null && firstCenter === null) firstCenter = center

    if (item.parent_id !== null) {
      // 둘 다 줄기 위에 있을 때만 줄기 선 (지금 문장에서 갈라져 나간 가지는 보통 선)
      const onPath = pathIds.has(item.id) && pathIds.has(item.parent_id)
      edges.push({
        id: `${item.parent_id}-${item.id}`,
        source: String(item.parent_id),
        target: String(item.id),
        type: 'smoothstep',
        style: {
          stroke: onPath ? 'var(--color-brand-600)' : 'var(--color-stone-300)',
          // 추천이 많이 붙은 가지를 조금 굵게 (F-16) — 눈에 거슬리지 않을 만큼만
          strokeWidth: (onPath ? 1.8 : 1) + Math.min(item.up_count, 6) * 0.2,
        },
      })
    }
  }

  return {
    nodes,
    edges,
    // 첫 문장이 깊이 0이므로 위쪽 끝은 언제나 0
    bounds: { x: minX, y: 0, width: Math.max(maxX - minX, 0), height: maxY },
    focus: focus ?? firstCenter,
  }
}

// 끌거나 고를 수 없는 칸은 라이브러리가 마우스를 아예 안 받게 막아 둠
// 우리 칸 안에는 누르는 단추가 있으므로 다시 받도록 열어 줌 (라이브러리가 일러 주는 방법)
const NODE_STYLE: CSSProperties = { pointerEvents: 'all' }

// 선이 붙는 자리 — 잇는 기능은 쓰지 않으므로 점이 보이지 않게 숨김
const HANDLE: CSSProperties = {
  width: 1,
  height: 1,
  minWidth: 1,
  minHeight: 1,
  border: 0,
  background: 'transparent',
  opacity: 0,
}

// 테두리는 지금 위치와 지나온 길을, 바탕은 문장이 남아 있는지를 알려 줌
const MARK_RING: Record<Mark, string> = {
  current: 'ring-2 ring-brand-700',
  path: 'ring-1 ring-brand-600',
  off: 'ring-1 ring-stone-200/60',
}

const MARK_FILL: Record<Mark, string> = {
  // 지금 읽는 문장: 포인트 색을 꽉 채우고 조금 띄워 멀리서도 한눈에 보이게
  current: 'bg-brand-600 text-white shadow-paper-lift',
  path: 'bg-brand-50 text-stone-900 shadow-paper',
  off: 'bg-white text-stone-600 shadow-paper',
}

// 신고로 접힌 문장·지운 문장 = 이야기에 생긴 빈자리 → 점선 테두리에 흐린 바탕 (D-63·D-69)
const HIDDEN_FILL = 'border border-dashed border-stone-300 bg-stone-100 text-stone-400'

// 끝맺은 갈래의 칸 (D-105) — 칸 아래에 굵은 줄 하나를 깔아 "여기서 끝났다"를 멀리서도 알아보게
// 색은 이미 쓰는 포인트 색의 진한 쪽 → 지금 읽는 칸(brand-600을 꽉 채운 칸) 위에서도 보이고,
// 테두리·바탕은 건드리지 않으므로 지금 위치 강조(ring-2 + 꽉 찬 바탕)가 여전히 가장 세게 보임
const ENDED_EDGE = 'bg-brand-700'

function SentenceMapNode({ id, data }: NodeProps<SentenceNode>) {
  const hidden = data.status !== 'active'
  const preview = data.preview ?? ''
  // 읽기 화면이 쓰는 말과 같게 (StoryPages의 괄호 문구)
  const label = hidden
    ? data.status === 'folded'
      ? '신고 처리된 문장'
      : '삭제된 문장'
    : // 서버가 20자에서 자름 → 딱 20자면 뒤에 더 있다는 뜻
      `${preview}${preview.length >= PREVIEW_LENGTH ? '…' : ''}`
  // 꼬리표 한 줄로 끝·책을 함께 알려 줌 (칸 안의 작은 글자는 멀리서는 읽히지 않으므로)
  const title = data.published
    ? `${label} (도서관의 책)`
    : data.ended
      ? `${label} (갈래 끝)`
      : label

  return (
    <>
      <Handle type="target" position={Position.Top} style={HANDLE} isConnectable={false} />
      <button
        type="button"
        onClick={() => data.onSelect(Number(id))}
        aria-current={data.mark === 'current' ? 'true' : undefined}
        title={title}
        className={`relative flex h-full w-full flex-col items-start justify-center gap-px rounded px-2 py-1.5 text-left text-[11px] leading-[1.4] ${
          hidden ? HIDDEN_FILL : MARK_FILL[data.mark]
        } ${MARK_RING[data.mark]}`}
      >
        <span className={`line-clamp-2 w-full ${hidden ? '' : 'font-serif'}`}>{label}</span>
        {/* 아래 줄: 끝 표시와 추천 수 — 둘 다 없으면 줄 자체가 안 나옴 */}
        {(data.ended || data.upCount > 0) && (
          <span className="flex shrink-0 items-center gap-1 text-[9px] tabular-nums opacity-70">
            {data.ended && (
              <span className="font-semibold">{data.published ? '도서관' : '끝'}</span>
            )}
            {/* 추천 수는 가지의 무게 — 작게, 없으면 아예 안 나옴 */}
            {data.upCount > 0 && (
              <span className="flex items-center gap-0.5">
                <CaretUp className="h-1.5 w-1.5" />
                {data.upCount}
              </span>
            )}
          </span>
        )}
        {/* 칸 아래의 굵은 줄 = 갈래가 끝난 자리. 테두리 대신 따로 그려서
            접힘·삭제 칸의 점선 테두리와 섞이지 않게 함 */}
        {data.ended && (
          <span
            aria-hidden
            className={`absolute inset-x-1 bottom-0 h-0.5 rounded-full ${
              hidden ? 'bg-stone-400' : ENDED_EDGE
            }`}
          />
        )}
        {/* 책이 된 갈래는 같은 밑줄을 한 줄 더 (덮인 책등처럼) — 색·테두리는 그대로라
            지금 읽는 칸의 강조(꽉 찬 바탕 + ring-2)를 이기지 않음 (D-107) */}
        {data.published && (
          <span
            aria-hidden
            className={`absolute inset-x-2 bottom-[3px] h-px rounded-full ${
              hidden ? 'bg-stone-400' : ENDED_EDGE
            }`}
          />
        )}
      </button>
      <Handle type="source" position={Position.Bottom} style={HANDLE} isConnectable={false} />
    </>
  )
}

// 라이브러리가 매번 새 꼴로 보지 않도록 한 번만 만들어 둠
const NODE_TYPES = { sentence: SentenceMapNode }

// 불러오는 동안 — 화면 다른 곳과 같은 모양 (연한 회색이 깜빡임)
function PaneSkeleton() {
  return <div className="h-full w-full animate-pulse bg-stone-200/70" aria-label="불러오는 중" />
}
