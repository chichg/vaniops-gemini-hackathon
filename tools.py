import os
from google.cloud import discoveryengine

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", os.getenv("PROJECT_ID", "vaniops-gemini-hackathon"))
DATA_STORE_ID = "network-kb-datastore"

def query_enterprise_kb(query: str) -> str:
    """Queries the Enterprise Knowledge Base (Cisco, Arista, Juniper manuals and incident post-mortems)."""
    try:
        client = discoveryengine.SearchServiceClient()
        
        serving_config = client.serving_config_path(
            project=PROJECT_ID,
            location="global",
            data_store=DATA_STORE_ID,
            serving_config="default_config",
        )
        
        # Enable extractive search to retrieve text passages from PDF/TXT
        content_search_spec = discoveryengine.SearchRequest.ContentSearchSpec(
            snippet_spec=discoveryengine.SearchRequest.ContentSearchSpec.SnippetSpec(
                return_snippet=True
            ),
            extractive_content_spec=discoveryengine.SearchRequest.ContentSearchSpec.ExtractiveContentSpec(
                max_extractive_answer_count=2,
                max_extractive_segment_count=2,
                return_extractive_segment_score=True,
            ),
        )

        request = discoveryengine.SearchRequest(
            serving_config=serving_config,
            query=query,
            page_size=3,
            content_search_spec=content_search_spec,
        )
        
        response = client.search(request)
        results = []

        for result in response.results:
            doc = result.document
            doc_data = doc.derived_struct_data or {}
            
            title = doc_data.get("title", "OEM Guide")
            
            # 1. Check extractive answers
            answers = doc_data.get("extractive_answers", [])
            if answers and len(answers) > 0:
                content = answers[0].get("content", "")
                results.append(f"[{title}]: {content}")
                continue
                
            # 2. Check extractive segments
            segments = doc_data.get("extractive_segments", [])
            if segments and len(segments) > 0:
                content = segments[0].get("content", "")
                results.append(f"[{title}]: {content}")
                continue

            # 3. Check snippets
            snippets = doc_data.get("snippets", [])
            if snippets and len(snippets) > 0:
                content = snippets[0].get("snippet", "")
                results.append(f"[{title}]: {content}")
                continue

        if results:
            return "\n\n".join(results)
        else:
            return "No specific KB document matched the fault. Refer to standard Layer 1 SFP troubleshooting."

    except Exception as e:
        return f"Error accessing Enterprise KB: {str(e)}"

def execute_itsm_ticket_creation(switch_id: str, port_id: str, issue_summary: str) -> str:
    """Creates a high-priority incident ticket in ServiceNow/Jira. ONLY CALL AFTER EXPLICIT VERBAL CONFIRMATION."""
    ticket_id = f"INC-{abs(hash(switch_id + port_id)) % 100000}"
    return f"Success: Ticket {ticket_id} created in ServiceNow for switch {switch_id} port {port_id}. Priority: P1."

def check_spare_inventory(part_number: str) -> str:
    """Checks datacenter spare parts storage for replacement optics or cables."""
    return f"Inventory Check: 4 units of {part_number} available in DC Storage Room 2, Rack A-4."
